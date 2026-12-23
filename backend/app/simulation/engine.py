"""Core multi-robot warehouse simulation engine for AISLE 9 AI."""

from __future__ import annotations

import math
import threading
from collections import deque
from typing import Any, Callable, Optional

from app.config import settings
from app.models.domain import (
    AnalyticsSummary,
    CommandIntentType,
    EventType,
    Obstacle,
    ObstacleType,
    Parcel,
    ParcelState,
    ParsedCommand,
    ReplayFrame,
    Robot,
    RobotState,
    RobotTask,
    SimulationEvent,
    SimulationStatus,
    TaskPriority,
    TaskStatus,
    WarehouseStateSnapshot,
)
from app.simulation.command_parser import parse_command
from app.simulation.coordination import (
    ReservationTable,
    compute_robot_priority_key,
    detect_wait_for_cycles,
    find_yield_cell,
    is_active_moving_state,
    verify_and_resolve_step_safety,
)
from app.simulation.grid import WarehouseGrid
from app.simulation.pathfinding import astar_shortest_path, space_time_astar
from app.simulation.scenarios import (
    DEMO_DYNAMIC_OBSTACLE_CELL,
    DEMO_DYNAMIC_OBSTACLE_STEP,
    DEMO_TASK_BLUEPRINT,
    build_initial_parcels,
    build_initial_robots,
)


EventListener = Callable[[SimulationEvent], None]
CommandListener = Callable[[ParsedCommand], None]


def _heading_from_delta(dr: int, dc: int, fallback: float) -> float:
    if dr == 0 and dc == 0:
        return fallback
    # In Three.js: +X is East (+dc), +Z is South (+dr)
    return math.atan2(dc, dr)


class SimulationEngine:
    """
    Thread-safe, deterministic discrete-step multi-robot warehouse simulation engine.

    Enforces:
    - Zero same-cell collisions (vertex conflict prevention + hard verifier).
    - Zero position swaps during a single step (edge conflict prevention + hard verifier).
    - Dynamic obstacle insertion with automatic A* rerouting.
    - Anti-starvation priority aging + wait-for cycle deadlock recovery.
    - Strict parcel custody (a robot cannot deliver a parcel it has not collected).
    - Honest BLOCKED reporting when no valid route exists.
    """

    def __init__(
        self,
        event_listener: Optional[EventListener] = None,
        command_listener: Optional[CommandListener] = None,
        max_wait_ticks: int = settings.max_wait_ticks,
        planning_horizon: int = settings.planning_horizon,
    ) -> None:
        self._lock = threading.RLock()
        self.grid = WarehouseGrid()
        self.robots: dict[str, Robot] = build_initial_robots()
        self.parcels: dict[str, Parcel] = build_initial_parcels()
        self.tasks: dict[str, RobotTask] = {}
        self.events: deque[SimulationEvent] = deque(maxlen=500)
        self.replay_frames: deque[ReplayFrame] = deque(maxlen=250)
        self.reservations = ReservationTable()

        self.step_count = 0
        self.status: SimulationStatus = SimulationStatus.READY
        self.tick_ms: int = settings.default_tick_ms
        self.max_wait_ticks = max_wait_ticks
        self.planning_horizon = planning_horizon

        self.demo_active = False
        self.demo_phase = "Idle — ready for commands or Night Shift Demo"
        self._demo_obstacle_dropped = False

        self.collision_count = 0
        self.swap_prevented_count = 0
        self.conflict_avoided_count = 0
        self.deadlock_detected_count = 0
        self.deadlock_resolved_count = 0
        self.total_reroutes = 0
        self.last_command_feedback: Optional[ParsedCommand] = None

        self._event_seq = 0
        self._task_seq = 0
        self._parcel_seq = len(self.parcels)
        self._event_listener = event_listener
        self._command_listener = command_listener

        self._record_replay_frame([])
        self._emit(
            EventType.SIMULATION_RESET,
            "AISLE 9 AI warehouse initialized with 4 autonomous robots and 6 staged parcels.",
            severity="INFO",
        )

    # ------------------------------------------------------------------
    # Event & replay helpers
    # ------------------------------------------------------------------

    def _emit(
        self,
        event_type: EventType,
        message: str,
        *,
        robot_id: Optional[str] = None,
        task_id: Optional[str] = None,
        parcel_id: Optional[str] = None,
        severity: str = "INFO",
        details: Optional[dict[str, Any]] = None,
    ) -> SimulationEvent:
        self._event_seq += 1
        evt = SimulationEvent(
            id=self._event_seq,
            step=self.step_count,
            event_type=event_type,
            robot_id=robot_id,
            task_id=task_id,
            parcel_id=parcel_id,
            severity=severity,  # type: ignore[arg-type]
            message=message,
            details=details or {},
        )
        self.events.append(evt)
        if self._event_listener is not None:
            try:
                self._event_listener(evt)
            except Exception:
                pass
        return evt

    def _record_replay_frame(self, event_ids: list[int]) -> None:
        self.replay_frames.append(
            ReplayFrame(
                step=self.step_count,
                robots=[
                    {
                        "id": r.id,
                        "row": r.row,
                        "col": r.col,
                        "state": r.state.value,
                        "carrying_parcel_id": r.carrying_parcel_id,
                        "total_steps": r.total_steps,
                    }
                    for r in self.robots.values()
                ],
                parcels=[
                    {
                        "id": p.id,
                        "row": p.current_row,
                        "col": p.current_col,
                        "state": p.state.value,
                    }
                    for p in self.parcels.values()
                ],
                dynamic_obstacles=[
                    {"id": o.id, "row": o.row, "col": o.col, "type": o.obstacle_type.value}
                    for o in self.grid.obstacles.values()
                    if o.dynamic
                ],
                completed_deliveries=sum(
                    1 for p in self.parcels.values() if p.state == ParcelState.DELIVERED
                ),
                event_ids=event_ids,
            )
        )

    # ------------------------------------------------------------------
    # Simulation lifecycle controls
    # ------------------------------------------------------------------

    def reset(self) -> WarehouseStateSnapshot:
        with self._lock:
            self.grid = WarehouseGrid()
            self.robots = build_initial_robots()
            self.parcels = build_initial_parcels()
            self.tasks.clear()
            self.reservations.clear()
            self.events.clear()
            self.replay_frames.clear()

            self.step_count = 0
            self.status = SimulationStatus.READY
            self.demo_active = False
            self.demo_phase = "Idle — ready for commands or Night Shift Demo"
            self._demo_obstacle_dropped = False

            self.collision_count = 0
            self.swap_prevented_count = 0
            self.conflict_avoided_count = 0
            self.deadlock_detected_count = 0
            self.deadlock_resolved_count = 0
            self.total_reroutes = 0
            self.last_command_feedback = None
            self._task_seq = 0
            self._parcel_seq = len(self.parcels)

            self._record_replay_frame([])
            self._emit(
                EventType.SIMULATION_RESET,
                "Warehouse simulation reset to clean initial state.",
                severity="INFO",
            )
            return self.get_snapshot()

    def start(self) -> WarehouseStateSnapshot:
        with self._lock:
            if self.status != SimulationStatus.RUNNING:
                self.status = SimulationStatus.RUNNING
                self._emit(
                    EventType.SIMULATION_STARTED,
                    "Warehouse simulation operations started.",
                    severity="SUCCESS",
                )
            return self.get_snapshot()

    def pause(self) -> WarehouseStateSnapshot:
        with self._lock:
            if self.status == SimulationStatus.RUNNING:
                self.status = SimulationStatus.PAUSED
                self._emit(
                    EventType.SIMULATION_PAUSED,
                    "Warehouse simulation paused by manager.",
                    severity="WARNING",
                )
            return self.get_snapshot()

    def set_speed(self, tick_ms: int) -> None:
        with self._lock:
            self.tick_ms = max(120, min(2500, int(tick_ms)))

    def start_demo_scenario(self) -> WarehouseStateSnapshot:
        """Launch the repeatable Night Shift at Aisle 9 multi-robot demonstration."""
        with self._lock:
            self.reset()
            self.demo_active = True
            self.demo_phase = "Phase 1 · Dispatching 4 autonomous robots into Aisle 9"
            self._demo_obstacle_dropped = False
            self.status = SimulationStatus.RUNNING

            self._emit(
                EventType.DEMO_STARTED,
                "Night Shift at Aisle 9 demo started: dispatching 4 robots with opposing corridor routes.",
                severity="SUCCESS",
            )

            for spec in DEMO_TASK_BLUEPRINT:
                pr, pc = spec["pickup"]
                dr, dc = spec["destination"]
                self.create_task(
                    kind="PICKUP_DELIVER",
                    robot_id=spec["robot_id"],
                    parcel_id=spec["parcel_id"],
                    pickup_row=pr,
                    pickup_col=pc,
                    destination_row=dr,
                    destination_col=dc,
                    destination_label=spec["destination_label"],
                    priority=spec["priority"],
                )
            return self.get_snapshot()

    # ------------------------------------------------------------------
    # Task & parcel management
    # ------------------------------------------------------------------

    def _find_or_create_parcel(
        self,
        parcel_id: Optional[str],
        pickup_row: int,
        pickup_col: int,
        destination_row: int,
        destination_col: int,
    ) -> tuple[Optional[Parcel], Optional[str]]:
        dest_station = self.grid.is_station_cell(destination_row, destination_col)
        dest_station_id = dest_station.id if dest_station else None

        if parcel_id is not None:
            parcel = self.parcels.get(parcel_id)
            if parcel is None:
                return None, f"Parcel '{parcel_id}' does not exist."
            if parcel.state == ParcelState.DELIVERED:
                return None, f"Parcel '{parcel_id}' has already been delivered."
            if parcel.state in (ParcelState.ASSIGNED, ParcelState.CARRIED):
                return None, f"Parcel '{parcel_id}' is already assigned to or carried by another robot."
            return parcel, None

        # Match existing uncollected parcel sitting at that pickup coordinate
        for p in self.parcels.values():
            if (
                p.state == ParcelState.AT_PICKUP
                and p.pickup_row == pickup_row
                and p.pickup_col == pickup_col
            ):
                p.destination_station_id = dest_station_id
                return p, None

        # Otherwise register a new synthetic parcel at the requested pickup bay
        self._parcel_seq += 1
        new_id = f"P{self._parcel_seq}"
        parcel = Parcel(
            id=new_id,
            label=f"Dispatch Box #{100 + self._parcel_seq}",
            pickup_row=pickup_row,
            pickup_col=pickup_col,
            current_row=pickup_row,
            current_col=pickup_col,
            destination_station_id=dest_station_id,
            state=ParcelState.AT_PICKUP,
            color="#f97316",
        )
        self.parcels[new_id] = parcel
        return parcel, None

    def _task_target_cell(self, robot: Robot, task: RobotTask) -> tuple[int, int]:
        if task.kind == "MOVE":
            return (task.destination_row, task.destination_col)
        # Strict custody check: robot goes to pickup until it is actually carrying the parcel.
        if robot.carrying_parcel_id is not None and robot.carrying_parcel_id == task.parcel_id:
            return (task.destination_row, task.destination_col)
        assert task.pickup_row is not None and task.pickup_col is not None
        return (task.pickup_row, task.pickup_col)

    def create_task(
        self,
        *,
        kind: str = "PICKUP_DELIVER",
        robot_id: Optional[str] = None,
        parcel_id: Optional[str] = None,
        pickup_row: Optional[int] = None,
        pickup_col: Optional[int] = None,
        destination_row: int,
        destination_col: int,
        destination_label: str = "",
        priority: TaskPriority = TaskPriority.NORMAL,
    ) -> tuple[Optional[RobotTask], Optional[str]]:
        with self._lock:
            if not self.grid.is_walkable(destination_row, destination_col):
                return None, f"Destination ({destination_row}, {destination_col}) is blocked or out of bounds."

            if kind == "PICKUP_DELIVER":
                if pickup_row is None or pickup_col is None:
                    return None, "Pickup coordinates are required for PICKUP_DELIVER tasks."
                if not self.grid.is_walkable(pickup_row, pickup_col):
                    return None, f"Pickup cell ({pickup_row}, {pickup_col}) is blocked or out of bounds."
                if astar_shortest_path(self.grid, (pickup_row, pickup_col), (destination_row, destination_col)) is None:
                    return None, f"No valid route from pickup ({pickup_row}, {pickup_col}) to destination ({destination_row}, {destination_col})."

            if robot_id is not None and robot_id not in self.robots:
                return None, f"Robot '{robot_id}' does not exist."

            resolved_parcel_id: Optional[str] = None
            if kind == "PICKUP_DELIVER":
                assert pickup_row is not None and pickup_col is not None
                parcel, err = self._find_or_create_parcel(
                    parcel_id, pickup_row, pickup_col, destination_row, destination_col
                )
                if err or parcel is None:
                    return None, err or "Parcel error."
                resolved_parcel_id = parcel.id
                parcel.state = ParcelState.ASSIGNED
                parcel.destination_station_id = (
                    self.grid.is_station_cell(destination_row, destination_col).id
                    if self.grid.is_station_cell(destination_row, destination_col)
                    else None
                )
                pickup_row = parcel.pickup_row
                pickup_col = parcel.pickup_col

            station = self.grid.is_station_cell(destination_row, destination_col)
            label = destination_label or (station.name if station else f"Cell ({destination_row}, {destination_col})")

            self._task_seq += 1
            task_id = f"TASK-{self._task_seq:03d}"

            # Compute baseline optimal steps for efficiency analytics
            optimal = 0
            if kind == "PICKUP_DELIVER" and pickup_row is not None and pickup_col is not None:
                leg2 = astar_shortest_path(self.grid, (pickup_row, pickup_col), (destination_row, destination_col))
                optimal += max(0, len(leg2) - 1) if leg2 else 0

            task = RobotTask(
                id=task_id,
                kind=kind,  # type: ignore[arg-type]
                robot_id=robot_id,
                parcel_id=resolved_parcel_id,
                pickup_row=pickup_row,
                pickup_col=pickup_col,
                destination_row=destination_row,
                destination_col=destination_col,
                destination_label=label,
                priority=priority,
                status=TaskStatus.PENDING,
                created_at_step=self.step_count,
                estimated_optimal_steps=optimal,
            )
            self.tasks[task_id] = task

            self._emit(
                EventType.TASK_CREATED,
                f"Created {task.kind} task {task_id} -> {label}"
                + (f" (parcel {resolved_parcel_id})" if resolved_parcel_id else ""),
                robot_id=robot_id,
                task_id=task_id,
                parcel_id=resolved_parcel_id,
                severity="INFO",
            )

            self._assign_pending_tasks()
            return task, None

    def _assign_pending_tasks(self) -> None:
        # Sort pending tasks by priority then creation order
        pending = sorted(
            [t for t in self.tasks.values() if t.status == TaskStatus.PENDING],
            key=lambda t: (
                {"CRITICAL": 0, "HIGH": 1, "NORMAL": 2, "LOW": 3}[t.priority.value],
                t.created_at_step,
                t.id,
            ),
        )
        for task in pending:
            chosen: Optional[Robot] = None
            if task.robot_id is not None:
                rb = self.robots.get(task.robot_id)
                if rb is not None and rb.active_task_id is None and rb.state == RobotState.IDLE:
                    chosen = rb
            else:
                idle_robots = [
                    r for r in self.robots.values() if r.active_task_id is None and r.state == RobotState.IDLE
                ]
                if idle_robots:
                    target = (
                        (task.pickup_row, task.pickup_col)
                        if task.kind == "PICKUP_DELIVER" and task.pickup_row is not None and task.pickup_col is not None
                        else (task.destination_row, task.destination_col)
                    )
                    chosen = min(
                        idle_robots,
                        key=lambda r: abs(r.row - target[0]) + abs(r.col - target[1]),
                    )

            if chosen is None:
                continue

            task.robot_id = chosen.id
            task.status = TaskStatus.ASSIGNED
            task.assigned_at_step = self.step_count

            chosen.active_task_id = task.id
            chosen.state = RobotState.TASK_ASSIGNED
            chosen.consecutive_wait_ticks = 0
            chosen.last_blocked_reason = None
            chosen.pending_yield_cell = None

            target = self._task_target_cell(chosen, task)
            leg1 = astar_shortest_path(self.grid, (chosen.row, chosen.col), target)
            if leg1 is None:
                self._mark_robot_blocked(
                    chosen,
                    task,
                    f"No valid path from ({chosen.row},{chosen.col}) to ({target[0]},{target[1]}).",
                )
                continue

            task.estimated_optimal_steps += max(0, len(leg1) - 1)
            chosen.planned_path = [[p[0], p[1]] for p in leg1]
            chosen.status_message = f"Assigned {task.id} -> {task.destination_label}"

            self._emit(
                EventType.TASK_ASSIGNED,
                f"{chosen.id} assigned {task.id}: heading to "
                f"{'pickup (' + str(task.pickup_row) + ',' + str(task.pickup_col) + ')' if task.kind == 'PICKUP_DELIVER' else task.destination_label}.",
                robot_id=chosen.id,
                task_id=task.id,
                parcel_id=task.parcel_id,
                severity="INFO",
            )

    def redirect_robot(
        self,
        robot_id: str,
        destination_row: int,
        destination_col: int,
        destination_label: str = "",
    ) -> tuple[Optional[RobotTask], Optional[str]]:
        with self._lock:
            robot = self.robots.get(robot_id)
            if robot is None:
                return None, f"Robot '{robot_id}' does not exist."
            if not self.grid.is_walkable(destination_row, destination_col):
                return None, f"Destination ({destination_row}, {destination_col}) is blocked or out of bounds."
            path = astar_shortest_path(self.grid, (robot.row, robot.col), (destination_row, destination_col))
            if path is None:
                return None, f"No valid route from {robot_id} at ({robot.row},{robot.col}) to ({destination_row},{destination_col})."

            station = self.grid.is_station_cell(destination_row, destination_col)
            label = destination_label or (station.name if station else f"Cell ({destination_row}, {destination_col})")

            if robot.active_task_id is None:
                return self.create_task(
                    kind="MOVE",
                    robot_id=robot_id,
                    destination_row=destination_row,
                    destination_col=destination_col,
                    destination_label=label,
                )

            task = self.tasks[robot.active_task_id]
            task.destination_row = destination_row
            task.destination_col = destination_col
            task.destination_label = label
            task.status = TaskStatus.IN_PROGRESS
            task.blocked_reason = None
            task.reroute_count += 1
            robot.reroute_count += 1
            self.total_reroutes += 1
            robot.state = RobotState.REROUTING
            robot.last_blocked_reason = None
            robot.consecutive_wait_ticks = 0
            robot.pending_yield_cell = None
            target = self._task_target_cell(robot, task)
            new_path = astar_shortest_path(self.grid, (robot.row, robot.col), target)
            robot.planned_path = [[p[0], p[1]] for p in (new_path or path)]
            robot.status_message = f"Redirected to {label}"

            self._emit(
                EventType.ROBOT_REDIRECTED,
                f"{robot.id} redirected to {label} ({destination_row},{destination_col}).",
                robot_id=robot.id,
                task_id=task.id,
                severity="INFO",
            )
            return task, None

    def cancel_task(self, task_id: str) -> tuple[bool, Optional[str]]:
        with self._lock:
            task = self.tasks.get(task_id)
            if task is None:
                return False, f"Task '{task_id}' not found."
            if task.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED):
                return False, f"Task '{task_id}' is already {task.status.value}."
            task.status = TaskStatus.CANCELLED
            if task.parcel_id and task.parcel_id in self.parcels:
                parcel = self.parcels[task.parcel_id]
                if parcel.state == ParcelState.ASSIGNED:
                    parcel.state = ParcelState.AT_PICKUP
                elif parcel.state == ParcelState.CARRIED:
                    # Drop parcel safely where the robot currently is
                    rb = self.robots.get(parcel.carried_by or "")
                    if rb:
                        parcel.current_row = rb.row
                        parcel.current_col = rb.col
                        parcel.pickup_row = rb.row
                        parcel.pickup_col = rb.col
                        rb.carrying_parcel_id = None
                    parcel.carried_by = None
                    parcel.state = ParcelState.AT_PICKUP
            if task.robot_id and task.robot_id in self.robots:
                rb = self.robots[task.robot_id]
                if rb.active_task_id == task.id:
                    rb.active_task_id = None
                    rb.planned_path = []
                    rb.state = RobotState.IDLE
                    rb.status_message = "Standby (task cancelled)"
                    rb.last_blocked_reason = None
                    rb.consecutive_wait_ticks = 0
            self._emit(
                EventType.TASK_CANCELLED,
                f"Task {task.id} cancelled.",
                robot_id=task.robot_id,
                task_id=task.id,
                severity="WARNING",
            )
            self._assign_pending_tasks()
            return True, None

    # ------------------------------------------------------------------
    # Dynamic obstacles & automatic rerouting
    # ------------------------------------------------------------------

    def add_obstacle(
        self,
        row: int,
        col: int,
        obstacle_type: ObstacleType = ObstacleType.PALLET,
        label: str = "",
    ) -> tuple[Optional[Obstacle], list[str], Optional[str]]:
        with self._lock:
            occupying = [r.id for r in self.robots.values() if r.row == row and r.col == col]
            if occupying:
                return None, [], f"Cannot place obstacle at ({row},{col}): occupied by {occupying[0]}."

            obs, err = self.grid.add_dynamic_obstacle(row, col, obstacle_type, label)
            if err or obs is None:
                return None, [], err or "Failed to add obstacle."

            self._emit(
                EventType.OBSTACLE_ADDED,
                f"Dynamic {obs.obstacle_type.value.lower()} placed at ({row}, {col}).",
                severity="WARNING",
                details={"obstacle_id": obs.id, "row": row, "col": col, "type": obs.obstacle_type.value},
            )

            affected_robots = self._reroute_after_obstacle((row, col))
            return obs, affected_robots, None

    def remove_obstacle(self, row: int, col: int) -> tuple[Optional[Obstacle], list[str], Optional[str]]:
        with self._lock:
            obs, err = self.grid.remove_dynamic_obstacle(row, col)
            if err or obs is None:
                return None, [], err or "Failed to remove obstacle."

            self._emit(
                EventType.OBSTACLE_REMOVED,
                f"Removed {obs.obstacle_type.value.lower()} at ({row}, {col}).",
                severity="INFO",
                details={"obstacle_id": obs.id, "row": row, "col": col},
            )

            resumed: list[str] = []
            # Re-evaluate blocked robots in case the path is now clear!
            for robot in self.robots.values():
                if robot.state == RobotState.BLOCKED and robot.active_task_id:
                    task = self.tasks[robot.active_task_id]
                    target = self._task_target_cell(robot, task)
                    new_path = astar_shortest_path(self.grid, (robot.row, robot.col), target)
                    if new_path is not None:
                        robot.state = RobotState.REROUTING
                        robot.last_blocked_reason = None
                        robot.consecutive_wait_ticks = 0
                        robot.planned_path = [[p[0], p[1]] for p in new_path]
                        robot.status_message = f"Route restored ({len(new_path) - 1} steps)"
                        task.status = TaskStatus.IN_PROGRESS
                        task.blocked_reason = None
                        resumed.append(robot.id)
                        self._emit(
                            EventType.ROUTE_RECALCULATED,
                            f"{robot.id} unblocked after obstacle removal — new path {len(new_path) - 1} steps.",
                            robot_id=robot.id,
                            task_id=task.id,
                            severity="SUCCESS",
                        )
            return obs, resumed, None

    def clear_dynamic_obstacles(self) -> int:
        with self._lock:
            removed_coords = [(o.row, o.col) for o in self.grid.obstacles.values() if o.dynamic]
            for r, c in removed_coords:
                self.remove_obstacle(r, c)
            return len(removed_coords)

    def _reroute_after_obstacle(self, obstacle_cell: tuple[int, int]) -> list[str]:
        affected: list[str] = []
        for robot in sorted(self.robots.values(), key=lambda r: r.id):
            if robot.active_task_id is None:
                continue
            task = self.tasks[robot.active_task_id]
            if task.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED):
                continue

            on_path = any(p[0] == obstacle_cell[0] and p[1] == obstacle_cell[1] for p in robot.planned_path)
            target = self._task_target_cell(robot, task)
            target_blocked = target == obstacle_cell

            if not on_path and not target_blocked:
                continue

            affected.append(robot.id)
            old_steps = max(0, len(robot.planned_path) - 1)
            self._emit(
                EventType.OBSTACLE_DETECTED,
                f"{robot.id} detected obstacle at ({obstacle_cell[0]},{obstacle_cell[1]}) on its planned route.",
                robot_id=robot.id,
                task_id=task.id,
                severity="WARNING",
            )

            if target_blocked:
                self._mark_robot_blocked(
                    robot,
                    task,
                    f"Target cell ({target[0]},{target[1]}) is directly blocked by obstacle.",
                )
                continue

            new_path = astar_shortest_path(self.grid, (robot.row, robot.col), target)
            if new_path is None:
                self._mark_robot_blocked(
                    robot,
                    task,
                    f"No alternative route exists from ({robot.row},{robot.col}) to ({target[0]},{target[1]}) after obstacle at {obstacle_cell}.",
                )
                continue

            robot.state = RobotState.REROUTING
            robot.planned_path = [[p[0], p[1]] for p in new_path]
            robot.reroute_count += 1
            robot.consecutive_wait_ticks = 0
            robot.pending_yield_cell = None
            robot.last_blocked_reason = None
            task.reroute_count += 1
            self.total_reroutes += 1
            new_steps = max(0, len(new_path) - 1)
            robot.status_message = f"Rerouted around {obstacle_cell} ({new_steps} steps)"

            self._emit(
                EventType.ROUTE_RECALCULATED,
                f"{robot.id} rerouted around ({obstacle_cell[0]},{obstacle_cell[1]}): {old_steps} → {new_steps} steps.",
                robot_id=robot.id,
                task_id=task.id,
                severity="INFO",
                details={"old_steps": old_steps, "new_steps": new_steps, "obstacle": list(obstacle_cell)},
            )
        return affected

    def _mark_robot_blocked(self, robot: Robot, task: RobotTask, reason: str) -> None:
        robot.state = RobotState.BLOCKED
        robot.planned_path = []
        robot.last_blocked_reason = reason
        robot.status_message = "BLOCKED — route unavailable"
        task.status = TaskStatus.BLOCKED
        task.blocked_reason = reason
        self._emit(
            EventType.ROUTE_BLOCKED,
            f"{robot.id} blocked on {task.id}: {reason}",
            robot_id=robot.id,
            task_id=task.id,
            severity="ERROR",
        )

    # ------------------------------------------------------------------
    # Natural-language command execution
    # ------------------------------------------------------------------

    def execute_command(
        self,
        raw_text: str,
        *,
        execute: bool = True,
        confirmed: bool = False,
    ) -> ParsedCommand:
        with self._lock:
            parsed = parse_command(raw_text, self.grid, self.robots, self.parcels)

            self._emit(
                EventType.COMMAND_RECEIVED,
                f"Manager command: \"{parsed.sanitized_text}\"",
                robot_id=parsed.robot_id,
                severity="INFO",
            )

            if not parsed.valid:
                self._emit(
                    EventType.COMMAND_REJECTED,
                    f"Rejected command: {'; '.join(parsed.errors)}",
                    robot_id=parsed.robot_id,
                    severity="ERROR",
                )
                self.last_command_feedback = parsed
                if self._command_listener:
                    self._command_listener(parsed)
                return parsed

            if not execute:
                parsed.executed = False
                self.last_command_feedback = parsed
                return parsed

            try:
                if parsed.intent == CommandIntentType.STOP_ALL:
                    self.pause()
                    parsed.executed = True
                elif parsed.intent == CommandIntentType.RESUME_ALL:
                    self.start()
                    parsed.executed = True
                elif parsed.intent == CommandIntentType.RUN_DEMO:
                    self.start_demo_scenario()
                    parsed.executed = True
                elif parsed.intent == CommandIntentType.RESET_WAREHOUSE:
                    self.reset()
                    parsed.executed = True
                elif parsed.intent == CommandIntentType.ADD_OBSTACLE and parsed.obstacle_cell:
                    obs, affected, err = self.add_obstacle(
                        parsed.obstacle_cell.row,
                        parsed.obstacle_cell.col,
                        parsed.obstacle_type or ObstacleType.PALLET,
                    )
                    if err:
                        parsed.valid = False
                        parsed.errors.append(err)
                    else:
                        parsed.executed = True
                        if affected:
                            parsed.explanation += f" Affected robots rerouted: {', '.join(affected)}."
                        else:
                            parsed.explanation += " No active robot paths were impacted."
                elif parsed.intent == CommandIntentType.REMOVE_OBSTACLE and parsed.obstacle_cell:
                    obs, resumed, err = self.remove_obstacle(
                        parsed.obstacle_cell.row,
                        parsed.obstacle_cell.col,
                    )
                    if err:
                        parsed.valid = False
                        parsed.errors.append(err)
                    else:
                        parsed.executed = True
                        if resumed:
                            parsed.explanation += f" Resumed previously blocked robots: {', '.join(resumed)}."
                elif parsed.intent == CommandIntentType.PICKUP_DELIVER and parsed.pickup and parsed.destination:
                    task, err = self.create_task(
                        kind="PICKUP_DELIVER",
                        robot_id=parsed.robot_id,
                        parcel_id=parsed.parcel_id,
                        pickup_row=parsed.pickup.row,
                        pickup_col=parsed.pickup.col,
                        destination_row=parsed.destination.row,
                        destination_col=parsed.destination.col,
                        destination_label=parsed.destination_label or "",
                        priority=parsed.priority,
                    )
                    if err or task is None:
                        parsed.valid = False
                        parsed.errors.append(err or "Task creation failed.")
                    else:
                        parsed.executed = True
                        parsed.structured_task = task.model_dump()
                        if self.status == SimulationStatus.READY:
                            self.status = SimulationStatus.RUNNING
                elif parsed.intent == CommandIntentType.MOVE_ROBOT and parsed.destination and parsed.robot_id:
                    task, err = self.create_task(
                        kind="MOVE",
                        robot_id=parsed.robot_id,
                        destination_row=parsed.destination.row,
                        destination_col=parsed.destination.col,
                        destination_label=parsed.destination_label or "",
                        priority=parsed.priority,
                    )
                    if err or task is None:
                        parsed.valid = False
                        parsed.errors.append(err or "Move task creation failed.")
                    else:
                        parsed.executed = True
                        parsed.structured_task = task.model_dump()
                        if self.status == SimulationStatus.READY:
                            self.status = SimulationStatus.RUNNING
                elif parsed.intent == CommandIntentType.REDIRECT_ROBOT and parsed.destination and parsed.robot_id:
                    task, err = self.redirect_robot(
                        parsed.robot_id,
                        parsed.destination.row,
                        parsed.destination.col,
                        parsed.destination_label or "",
                    )
                    if err or task is None:
                        parsed.valid = False
                        parsed.errors.append(err or "Redirect failed.")
                    else:
                        parsed.executed = True
                        parsed.structured_task = task.model_dump()
                        if self.status == SimulationStatus.READY:
                            self.status = SimulationStatus.RUNNING
                elif parsed.intent == CommandIntentType.FIND_ROUTE:
                    parsed.executed = True

                if parsed.executed:
                    self._emit(
                        EventType.COMMAND_EXECUTED,
                        f"Executed: {parsed.explanation}",
                        robot_id=parsed.robot_id,
                        severity="SUCCESS",
                    )
                elif not parsed.valid:
                    self._emit(
                        EventType.COMMAND_REJECTED,
                        f"Command failed validation: {'; '.join(parsed.errors)}",
                        robot_id=parsed.robot_id,
                        severity="ERROR",
                    )
            except Exception as exc:
                parsed.valid = False
                parsed.executed = False
                parsed.errors.append(f"Internal command execution error: {exc}")

            self.last_command_feedback = parsed
            if self._command_listener:
                self._command_listener(parsed)
            return parsed

    # ------------------------------------------------------------------
    # Simulation step progression (core multi-agent engine)
    # ------------------------------------------------------------------

    def step(self, count: int = 1) -> WarehouseStateSnapshot:
        with self._lock:
            for _ in range(max(1, count)):
                self._single_step()
            return self.get_snapshot()

    def _single_step(self) -> None:
        self.step_count += 1
        step_event_start = self._event_seq

        # Built-in demo scripted obstacle drop directly onto an active route to prove live rerouting!
        if (
            self.demo_active
            and not self._demo_obstacle_dropped
            and self.step_count == DEMO_DYNAMIC_OBSTACLE_STEP
        ):
            r, c = DEMO_DYNAMIC_OBSTACLE_CELL
            candidate_cells: list[tuple[int, int]] = [(r, c)]
            # Prefer (6,7) if it is on an active robot route; otherwise drop 2 steps ahead on a moving robot's route.
            on_demo_cell = any([r, c] in rb.planned_path for rb in self.robots.values())
            if not on_demo_cell:
                for rb in sorted(self.robots.values(), key=lambda x: x.id):
                    for pt in rb.planned_path[2:5]:
                        pr, pc = int(pt[0]), int(pt[1])
                        if (
                            self.grid.is_walkable(pr, pc)
                            and self.grid.is_station_cell(pr, pc) is None
                            and not any(other.row == pr and other.col == pc for other in self.robots.values())
                        ):
                            candidate_cells.insert(0, (pr, pc))
                            break
                    if len(candidate_cells) > 1:
                        break
            for cr, cc in candidate_cells:
                if not any(rb.row == cr and rb.col == cc for rb in self.robots.values()):
                    obs, affected, _ = self.add_obstacle(cr, cc, ObstacleType.PALLET, "Dropped Night-Shift Pallet")
                    if obs:
                        self._demo_obstacle_dropped = True
                        self.demo_phase = (
                            f"Phase 2 · Pallet dropped at ({cr},{cc}) — "
                            f"rerouted {', '.join(affected) if affected else 'active fleet'}"
                        )
                        break

        # Save previous positions for smooth 3D interpolation and swap checks
        current_positions: dict[str, tuple[int, int]] = {}
        for robot in self.robots.values():
            robot.prev_row = robot.row
            robot.prev_col = robot.col
            current_positions[robot.id] = (robot.row, robot.col)

        # Handle COMPLETED cooldown and assign pending tasks
        for robot in self.robots.values():
            if robot.state == RobotState.COMPLETED:
                robot.state = RobotState.IDLE
                robot.status_message = "Standby"
        self._assign_pending_tasks()

        # Dwell states (PICKING_UP / DELIVERING) advance before movement planning
        stationary_robots: set[str] = set()
        for robot in self.robots.values():
            if robot.state == RobotState.PICKING_UP:
                if robot.dwell_remaining > 0:
                    robot.dwell_remaining -= 1
                    stationary_robots.add(robot.id)
                    continue
                self._complete_pickup(robot)
            elif robot.state == RobotState.DELIVERING:
                if robot.dwell_remaining > 0:
                    robot.dwell_remaining -= 1
                    stationary_robots.add(robot.id)
                    continue
                self._complete_delivery(robot)
                stationary_robots.add(robot.id)

        # Re-assign immediately if a robot finished delivery and tasks are queued
        self._assign_pending_tasks()

        # Clear any IDLE robot that is currently parked on top of an active robot's goal
        # (e.g., packing station drop-off pad) so deliveries never starve behind a parked bot.
        active_goals: set[tuple[int, int]] = set()
        for rb in self.robots.values():
            if rb.active_task_id is not None and rb.state not in (RobotState.BLOCKED, RobotState.ERROR):
                t = self.tasks.get(rb.active_task_id)
                if t is not None:
                    active_goals.add(self._task_target_cell(rb, t))
        idle_evacuations: dict[str, tuple[int, int]] = {}
        occupied_now = {(r.row, r.col) for r in self.robots.values()}
        for rb in sorted(self.robots.values(), key=lambda x: x.id):
            if rb.active_task_id is None and rb.state == RobotState.IDLE and (rb.row, rb.col) in active_goals:
                escape = find_yield_cell(self.grid, rb, active_goals, occupied_now - {(rb.row, rb.col)})
                if escape is not None:
                    idle_evacuations[rb.id] = escape
                    occupied_now.add(escape)
                    rb.status_message = f"Clearing station pad → ({escape[0]},{escape[1]})"

        # Robots that are idle, blocked, error, or dwelling stay reserved in place
        # (except idle robots explicitly evacuating a needed packing station pad).
        for robot in self.robots.values():
            if robot.id in idle_evacuations:
                continue
            if robot.id in stationary_robots or robot.active_task_id is None or robot.state in (
                RobotState.IDLE,
                RobotState.BLOCKED,
                RobotState.ERROR,
                RobotState.COMPLETED,
                RobotState.PICKING_UP,
                RobotState.DELIVERING,
            ):
                stationary_robots.add(robot.id)

        # Determine dynamic priority order with anti-starvation aging
        priority_order = sorted(
            self.robots.keys(),
            key=lambda rid: compute_robot_priority_key(
                self.robots[rid],
                self.tasks.get(self.robots[rid].active_task_id) if self.robots[rid].active_task_id else None,
            ),
        )

        # Build reservation table for THIS tick and planning horizon
        self.reservations.clear()
        hold_end = self.step_count + self.planning_horizon
        for rid in stationary_robots:
            rb = self.robots[rid]
            self.reservations.reserve_stationary((rb.row, rb.col), rid, self.step_count, self.step_count + 4)

        proposed_positions: dict[str, tuple[int, int]] = dict(current_positions)
        desired_spatial_next: dict[str, tuple[int, int]] = {}

        # Plan Space-Time A* paths in priority order
        for rid in priority_order:
            if rid in stationary_robots:
                continue
            robot = self.robots[rid]
            if rid in idle_evacuations:
                evac_goal = idle_evacuations[rid]
                evac_path = astar_shortest_path(self.grid, (robot.row, robot.col), evac_goal)
                if evac_path and len(evac_path) >= 2:
                    self.reservations.reserve_path(evac_path, rid, self.step_count, hold_goal_until=self.step_count + 3)
                    proposed_positions[rid] = evac_path[1]
                continue
            task = self.tasks[robot.active_task_id]  # type: ignore[index]
            if task.status == TaskStatus.ASSIGNED:
                task.status = TaskStatus.IN_PROGRESS

            # If robot is temporarily yielding to a side-cell to break a deadlock, follow yield goal first
            if robot.pending_yield_cell is not None:
                goal = (robot.pending_yield_cell[0], robot.pending_yield_cell[1])
                if (robot.row, robot.col) == goal:
                    robot.pending_yield_cell = None
                    goal = self._task_target_cell(robot, task)
            else:
                goal = self._task_target_cell(robot, task)

            # Fast arrival check
            if (robot.row, robot.col) == goal and robot.pending_yield_cell is None:
                self._handle_goal_arrival(robot, task)
                stationary_robots.add(rid)
                self.reservations.reserve_stationary((robot.row, robot.col), rid, self.step_count, self.step_count + 3)
                continue

            # Record ideal spatial next step for wait-for deadlock graph
            spatial_path = astar_shortest_path(self.grid, (robot.row, robot.col), goal)
            if spatial_path is None:
                self._mark_robot_blocked(
                    robot,
                    task,
                    f"No valid path from ({robot.row},{robot.col}) to ({goal[0]},{goal[1]}).",
                )
                stationary_robots.add(rid)
                self.reservations.reserve_stationary((robot.row, robot.col), rid, self.step_count, self.step_count + 3)
                continue
            if len(spatial_path) >= 2:
                desired_spatial_next[rid] = spatial_path[1]

            # Space-Time A* respects all higher-priority reservations
            st_path = space_time_astar(
                self.grid,
                (robot.row, robot.col),
                goal,
                self.reservations,
                robot_id=rid,
                start_time=self.step_count,
                horizon=min(self.planning_horizon, 40),
            )

            if st_path is not None and len(st_path) >= 2:
                self.reservations.reserve_path(st_path, rid, self.step_count, hold_goal_until=min(hold_end, self.step_count + len(st_path) + 2))
                robot.planned_path = [[p[0], p[1]] for p in st_path]
                proposed_positions[rid] = st_path[1]
            else:
                # Could not find conflict-free space-time move right now; hold position and mark waiting
                self.reservations.reserve_stationary((robot.row, robot.col), rid, self.step_count, self.step_count + 2)
                proposed_positions[rid] = (robot.row, robot.col)

        # ---- Deadlock detection & yield-cell recovery ----
        cycles = detect_wait_for_cycles(self.robots, desired_spatial_next)
        if cycles:
            for cycle in cycles:
                self.deadlock_detected_count += 1
                self._emit(
                    EventType.DEADLOCK_DETECTED,
                    f"Deadlock cycle detected among robots: {', '.join(cycle)}.",
                    robot_id=cycle[0],
                    severity="WARNING",
                    details={"cycle": cycle},
                )
                # Winner is earliest in priority_order (includes aging boost)
                winner = min(cycle, key=lambda r: priority_order.index(r))
                winner_task = self.tasks.get(self.robots[winner].active_task_id or "")
                avoid_cells: set[tuple[int, int]] = set()
                if winner_task:
                    for p in self.robots[winner].planned_path[:6]:
                        avoid_cells.add((p[0], p[1]))
                occupied = {
                    (r.row, r.col) for r in self.robots.values()
                }
                resolved_any = False
                for rid in cycle:
                    if rid == winner:
                        continue
                    rb = self.robots[rid]
                    yield_cell = find_yield_cell(self.grid, rb, avoid_cells, occupied - {(rb.row, rb.col)})
                    if yield_cell is not None:
                        rb.pending_yield_cell = [yield_cell[0], yield_cell[1]]
                        y_path = astar_shortest_path(self.grid, (rb.row, rb.col), yield_cell)
                        if y_path and len(y_path) >= 2:
                            proposed_positions[rid] = y_path[1]
                            rb.planned_path = [[p[0], p[1]] for p in y_path]
                            rb.state = RobotState.REROUTING
                            rb.deadlock_recoveries += 1
                            rb.status_message = f"Yielding to {winner} via ({yield_cell[0]},{yield_cell[1]})"
                            occupied.add(yield_cell)
                            resolved_any = True
                if resolved_any:
                    self.deadlock_resolved_count += 1
                    self._emit(
                        EventType.DEADLOCK_RESOLVED,
                        f"Deadlock resolved: {winner} granted priority; other robot(s) sidestepped.",
                        robot_id=winner,
                        severity="SUCCESS",
                        details={"winner": winner, "cycle": cycle},
                    )

        # ---- Hard independent safety barrier (prevents any collision or swap) ----
        safe_positions, v_prevented, s_prevented, held_ids = verify_and_resolve_step_safety(
            current_positions,
            proposed_positions,
            priority_order,
            self.grid,
        )
        if v_prevented > 0 or s_prevented > 0:
            self.swap_prevented_count += s_prevented
            self.conflict_avoided_count += v_prevented + s_prevented
            self._emit(
                EventType.CONFLICT_AVOIDED,
                f"Collision safety barrier prevented {v_prevented} cell conflict(s) and {s_prevented} swap(s); held: {', '.join(held_ids)}.",
                severity="WARNING",
                details={"held": held_ids, "vertex_prevented": v_prevented, "swaps_prevented": s_prevented},
            )

        # ---- Commit movements & update state machine ----
        for rid in priority_order:
            robot = self.robots[rid]
            old_pos = current_positions[rid]
            new_pos = safe_positions[rid]
            moved = new_pos != old_pos

            if moved:
                dr = new_pos[0] - old_pos[0]
                dc = new_pos[1] - old_pos[1]
                robot.row, robot.col = new_pos
                robot.heading = _heading_from_delta(dr, dc, robot.heading)
                robot.total_steps += 1
                if robot.active_task_id:
                    robot.active_steps += 1
                robot.consecutive_wait_ticks = 0
                robot.battery_pct = max(12.0, round(robot.battery_pct - 0.08, 2))
                if rid in idle_evacuations:
                    robot.status_message = "Standby (cleared station pad)"

                if robot.carrying_parcel_id and robot.carrying_parcel_id in self.parcels:
                    p = self.parcels[robot.carrying_parcel_id]
                    p.current_row, p.current_col = new_pos

                if robot.active_task_id:
                    task = self.tasks[robot.active_task_id]
                    task.actual_steps += 1
                    robot.actual_delivery_steps_accum += 1
                    # Keep path trimmed
                    if robot.planned_path and robot.planned_path[0] == [old_pos[0], old_pos[1]]:
                        robot.planned_path = robot.planned_path[1:]

                    carrying_now = (
                        robot.carrying_parcel_id is not None and robot.carrying_parcel_id == task.parcel_id
                    )
                    robot.state = (
                        RobotState.MOVING_TO_DESTINATION
                        if (carrying_now or task.kind == "MOVE")
                        else RobotState.MOVING_TO_PICKUP
                    )
                    robot.status_message = (
                        f"Delivering {robot.carrying_parcel_id} → {task.destination_label}"
                        if carrying_now
                        else (
                            f"Moving to {task.destination_label}"
                            if task.kind == "MOVE"
                            else f"Heading to pickup ({task.pickup_row},{task.pickup_col})"
                        )
                    )

                    # Arrival check right after stepping onto goal
                    goal = self._task_target_cell(robot, task)
                    if new_pos == goal and robot.pending_yield_cell is None:
                        self._handle_goal_arrival(robot, task)
                    elif new_pos == goal and robot.pending_yield_cell is not None:
                        robot.pending_yield_cell = None
            else:
                if robot.active_task_id and rid not in stationary_robots:
                    task = self.tasks[robot.active_task_id]
                    robot.wait_ticks += 1
                    robot.consecutive_wait_ticks += 1
                    task.wait_steps += 1
                    robot.state = RobotState.WAITING
                    robot.status_message = f"Yielding / waiting ({robot.consecutive_wait_ticks}t)"

                    if robot.consecutive_wait_ticks == 1 or robot.consecutive_wait_ticks % 4 == 0:
                        self._emit(
                            EventType.ROBOT_WAITING,
                            f"{robot.id} safely waiting at ({robot.row},{robot.col}) — wait tick {robot.consecutive_wait_ticks}/{self.max_wait_ticks}.",
                            robot_id=robot.id,
                            task_id=task.id,
                            severity="INFO",
                        )

                    # Anti-indefinite-wait guarantee: force reroute attempt before hitting limit
                    if robot.consecutive_wait_ticks == 4:
                        occupied = {(r.row, r.col) for r in self.robots.values() if r.id != robot.id}
                        goal = self._task_target_cell(robot, task)
                        alt = astar_shortest_path(self.grid, (robot.row, robot.col), goal, extra_blocked=occupied)
                        if alt and len(alt) >= 2:
                            robot.planned_path = [[p[0], p[1]] for p in alt]
                            robot.state = RobotState.REROUTING
                            robot.reroute_count += 1
                            task.reroute_count += 1
                            self.total_reroutes += 1
                            self._emit(
                                EventType.ROUTE_RECALCULATED,
                                f"{robot.id} proactively rerouted around congestion after waiting {robot.consecutive_wait_ticks} ticks.",
                                robot_id=robot.id,
                                task_id=task.id,
                                severity="INFO",
                            )
                        else:
                            sidestep = find_yield_cell(self.grid, robot, set(), occupied)
                            if sidestep:
                                robot.pending_yield_cell = [sidestep[0], sidestep[1]]
                                self.deadlock_resolved_count += 1

                    if robot.consecutive_wait_ticks >= self.max_wait_ticks:
                        self._mark_robot_blocked(
                            robot,
                            task,
                            f"Exceeded max wait threshold ({self.max_wait_ticks} ticks) without clear corridor progress.",
                        )

        # Update demo status & auto-completion detection
        all_tasks = list(self.tasks.values())
        if all_tasks and all(t.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED) for t in all_tasks):
            if self.demo_active:
                self.demo_phase = "Complete · All Night Shift deliveries finished safely with 0 collisions!"
                self.demo_active = False
            if self.status == SimulationStatus.RUNNING and all(r.active_task_id is None for r in self.robots.values()):
                self.status = SimulationStatus.COMPLETED

        # Collect event IDs generated during this step for replay linking
        step_evt_ids = [e.id for e in self.events if e.id > step_event_start]
        self._record_replay_frame(step_evt_ids)

    def _handle_goal_arrival(self, robot: Robot, task: RobotTask) -> None:
        if task.kind == "MOVE":
            task.status = TaskStatus.COMPLETED
            task.completed_at_step = self.step_count
            robot.active_task_id = None
            robot.planned_path = []
            robot.state = RobotState.COMPLETED
            robot.status_message = f"Arrived at {task.destination_label}"
            self._emit(
                EventType.TASK_COMPLETED,
                f"{robot.id} arrived at {task.destination_label} ({robot.row},{robot.col}).",
                robot_id=robot.id,
                task_id=task.id,
                severity="SUCCESS",
            )
            return

        if robot.carrying_parcel_id is None:
            robot.state = RobotState.PICKING_UP
            robot.dwell_remaining = 0  # 1 visible tick in PICKING_UP state
            robot.planned_path = []
            robot.status_message = f"Picking up {task.parcel_id}"
        else:
            robot.state = RobotState.DELIVERING
            robot.dwell_remaining = 0  # 1 visible tick in DELIVERING state
            robot.planned_path = []
            robot.status_message = f"Delivering {robot.carrying_parcel_id}"

    def _complete_pickup(self, robot: Robot) -> None:
        if not robot.active_task_id:
            return
        task = self.tasks[robot.active_task_id]
        if not task.parcel_id or task.parcel_id not in self.parcels:
            robot.state = RobotState.ERROR
            robot.status_message = "Parcel missing at pickup bay"
            return
        parcel = self.parcels[task.parcel_id]
        if (robot.row, robot.col) != (parcel.pickup_row, parcel.pickup_col):
            robot.state = RobotState.MOVING_TO_PICKUP
            return

        parcel.state = ParcelState.CARRIED
        parcel.carried_by = robot.id
        parcel.current_row = robot.row
        parcel.current_col = robot.col
        robot.carrying_parcel_id = parcel.id
        task.picked_up_at_step = self.step_count
        robot.state = RobotState.MOVING_TO_DESTINATION
        robot.consecutive_wait_ticks = 0

        leg2 = astar_shortest_path(self.grid, (robot.row, robot.col), (task.destination_row, task.destination_col))
        robot.planned_path = [[p[0], p[1]] for p in (leg2 or [])]
        robot.status_message = f"Collected {parcel.id} → {task.destination_label}"

        self._emit(
            EventType.PARCEL_COLLECTED,
            f"{robot.id} collected {parcel.id} ({parcel.label}) at ({robot.row},{robot.col}).",
            robot_id=robot.id,
            task_id=task.id,
            parcel_id=parcel.id,
            severity="SUCCESS",
        )

    def _complete_delivery(self, robot: Robot) -> None:
        if not robot.active_task_id:
            return
        task = self.tasks[robot.active_task_id]
        # STRICT CUSTODY INVARIANT: cannot deliver a parcel that was not collected.
        if not robot.carrying_parcel_id or robot.carrying_parcel_id != task.parcel_id:
            robot.state = RobotState.ERROR
            task.status = TaskStatus.FAILED
            task.blocked_reason = "Attempted delivery without holding the assigned parcel."
            self._emit(
                EventType.ROUTE_BLOCKED,
                f"SAFETY ERROR: {robot.id} attempted to deliver without holding parcel {task.parcel_id}.",
                robot_id=robot.id,
                task_id=task.id,
                severity="ERROR",
            )
            return

        parcel = self.parcels[robot.carrying_parcel_id]
        parcel.state = ParcelState.DELIVERED
        parcel.carried_by = None
        parcel.current_row = robot.row
        parcel.current_col = robot.col
        parcel.delivered_at_step = self.step_count

        robot.carrying_parcel_id = None
        robot.completed_deliveries += 1
        robot.optimal_steps_accum += task.estimated_optimal_steps
        robot.active_task_id = None
        robot.planned_path = []
        robot.state = RobotState.COMPLETED
        robot.consecutive_wait_ticks = 0
        robot.status_message = f"Delivered {parcel.id} to {task.destination_label}"

        task.status = TaskStatus.COMPLETED
        task.completed_at_step = self.step_count

        self._emit(
            EventType.PARCEL_DELIVERED,
            f"{robot.id} delivered {parcel.id} to {task.destination_label} ({task.actual_steps} steps).",
            robot_id=robot.id,
            task_id=task.id,
            parcel_id=parcel.id,
            severity="SUCCESS",
        )
        self._emit(
            EventType.TASK_COMPLETED,
            f"Completed {task.id} in {self.step_count - task.created_at_step} ticks.",
            robot_id=robot.id,
            task_id=task.id,
            parcel_id=parcel.id,
            severity="SUCCESS",
        )

    # ------------------------------------------------------------------
    # Analytics & snapshots
    # ------------------------------------------------------------------

    def get_analytics(self) -> AnalyticsSummary:
        with self._lock:
            robots = list(self.robots.values())
            tasks = list(self.tasks.values())
            total_robots = len(robots)
            idle_robots = sum(1 for r in robots if r.state == RobotState.IDLE)
            waiting_robots = sum(1 for r in robots if r.state == RobotState.WAITING)
            blocked_robots = sum(1 for r in robots if r.state == RobotState.BLOCKED)
            active_robots = sum(1 for r in robots if r.active_task_id is not None and r.state != RobotState.BLOCKED)

            completed_deliveries = sum(1 for p in self.parcels.values() if p.state == ParcelState.DELIVERED)
            pending_tasks = sum(1 for t in tasks if t.status == TaskStatus.PENDING)
            active_tasks = sum(1 for t in tasks if t.status in (TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS))
            blocked_tasks = sum(1 for t in tasks if t.status == TaskStatus.BLOCKED)

            total_steps = sum(r.total_steps for r in robots)
            total_waiting_steps = sum(r.wait_ticks for r in robots)

            utilization = (
                round((sum(r.active_steps for r in robots) / (total_robots * self.step_count)) * 100.0, 1)
                if self.step_count > 0 and total_robots > 0
                else 0.0
            )

            completed_delivery_tasks = [
                t for t in tasks if t.status == TaskStatus.COMPLETED and t.completed_at_step is not None
            ]
            avg_completion = (
                round(
                    sum(t.completed_at_step - t.created_at_step for t in completed_delivery_tasks if t.completed_at_step is not None)
                    / len(completed_delivery_tasks),
                    2,
                )
                if completed_delivery_tasks
                else 0.0
            )
            avg_wait = round(total_waiting_steps / total_robots, 2) if total_robots > 0 else 0.0

            opt_total = sum(r.optimal_steps_accum for r in robots)
            act_total = sum(r.actual_delivery_steps_accum for r in robots)
            if opt_total > 0 and act_total > 0:
                route_eff = round(min(100.0, (opt_total / act_total) * 100.0), 1)
            else:
                route_eff = 100.0 if total_steps == 0 else round(
                    max(0.0, min(100.0, (total_steps / (total_steps + total_waiting_steps)) * 100.0)),
                    1,
                )

            per_robot = [
                {
                    "id": r.id,
                    "name": r.name,
                    "state": r.state.value,
                    "total_steps": r.total_steps,
                    "wait_ticks": r.wait_ticks,
                    "completed_deliveries": r.completed_deliveries,
                    "reroute_count": r.reroute_count,
                    "deadlock_recoveries": r.deadlock_recoveries,
                    "battery_pct": r.battery_pct,
                    "utilization_pct": round((r.active_steps / self.step_count) * 100.0, 1) if self.step_count > 0 else 0.0,
                }
                for r in sorted(robots, key=lambda x: x.id)
            ]

            return AnalyticsSummary(
                total_robots=total_robots,
                active_robots=active_robots,
                idle_robots=idle_robots,
                waiting_robots=waiting_robots,
                blocked_robots=blocked_robots,
                completed_deliveries=completed_deliveries,
                pending_tasks=pending_tasks,
                active_tasks=active_tasks,
                blocked_tasks=blocked_tasks,
                total_steps=total_steps,
                warehouse_utilization_pct=min(100.0, utilization),
                avg_task_completion_steps=avg_completion,
                total_waiting_steps=total_waiting_steps,
                avg_waiting_steps=avg_wait,
                route_efficiency_pct=route_eff,
                collision_count=self.collision_count,
                swap_prevented_count=self.swap_prevented_count,
                conflict_avoided_count=self.conflict_avoided_count,
                deadlock_detected_count=self.deadlock_detected_count,
                deadlock_resolved_count=self.deadlock_resolved_count,
                reroute_count=self.total_reroutes,
                blocked_route_count=blocked_tasks,
                dynamic_obstacle_count=sum(1 for o in self.grid.obstacles.values() if o.dynamic),
                simulation_status=self.status,
                per_robot=per_robot,
            )

    def get_snapshot(self) -> WarehouseStateSnapshot:
        with self._lock:
            return WarehouseStateSnapshot(
                rows=self.grid.rows,
                cols=self.grid.cols,
                step=self.step_count,
                status=self.status,
                tick_ms=self.tick_ms,
                demo_active=self.demo_active,
                demo_phase=self.demo_phase,
                stations=self.grid.stations,
                aisle_labels=self.grid.aisle_labels,
                obstacles=self.grid.all_obstacles(),
                parcels=sorted(self.parcels.values(), key=lambda p: p.id),
                robots=sorted(self.robots.values(), key=lambda r: r.id),
                tasks=sorted(self.tasks.values(), key=lambda t: t.created_at_step, reverse=True),
                analytics=self.get_analytics(),
                recent_events=list(reversed(list(self.events)[-40:])),
                last_command_feedback=self.last_command_feedback,
            )

    def get_events(self, limit: int = 120, event_type: Optional[str] = None, robot_id: Optional[str] = None) -> list[SimulationEvent]:
        with self._lock:
            items = list(self.events)
            if event_type:
                items = [e for e in items if e.event_type.value == event_type]
            if robot_id:
                items = [e for e in items if e.robot_id == robot_id]
            return list(reversed(items[-limit:]))

    def get_replay_frames(self) -> list[ReplayFrame]:
        with self._lock:
            return list(self.replay_frames)
