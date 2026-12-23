"""Multi-agent reservation scheduling, conflict prevention, and deadlock detection/recovery."""

from __future__ import annotations

from collections import deque
from typing import Optional

from app.models.domain import PRIORITY_WEIGHT, Robot, RobotState, RobotTask
from app.simulation.grid import WarehouseGrid


class ReservationTable:
    """
    Space-time reservation table preventing:
    1. Vertex conflicts (two robots occupying the same cell at tick t).
    2. Edge/swap conflicts (two robots exchanging positions between tick t and t+1).
    """

    def __init__(self) -> None:
        self._vertices: dict[tuple[int, int, int], str] = {}
        self._edges: dict[tuple[int, int, int, int, int], str] = {}

    def clear(self) -> None:
        self._vertices.clear()
        self._edges.clear()

    def reserve_vertex(self, t: int, cell: tuple[int, int], robot_id: str) -> None:
        self._vertices[(t, cell[0], cell[1])] = robot_id

    def reserve_edge(
        self,
        t: int,
        src: tuple[int, int],
        dst: tuple[int, int],
        robot_id: str,
    ) -> None:
        if src == dst:
            return
        self._edges[(t, src[0], src[1], dst[0], dst[1])] = robot_id

    def reserve_stationary(
        self,
        cell: tuple[int, int],
        robot_id: str,
        start_time: int,
        end_time: int,
    ) -> None:
        for t in range(start_time, end_time + 1):
            self.reserve_vertex(t, cell, robot_id)

    def reserve_path(
        self,
        path: list[tuple[int, int]],
        robot_id: str,
        start_time: int,
        hold_goal_until: Optional[int] = None,
    ) -> None:
        if not path:
            return
        for idx, cell in enumerate(path):
            t = start_time + idx
            self.reserve_vertex(t, cell, robot_id)
            if idx > 0:
                prev = path[idx - 1]
                self.reserve_edge(t - 1, prev, cell, robot_id)
        if hold_goal_until is not None:
            goal = path[-1]
            goal_t = start_time + len(path) - 1
            for t in range(goal_t + 1, hold_goal_until + 1):
                self.reserve_vertex(t, goal, robot_id)

    def is_vertex_reserved(
        self,
        t: int,
        cell: tuple[int, int],
        ignore_robot: Optional[str] = None,
    ) -> bool:
        owner = self._vertices.get((t, cell[0], cell[1]))
        return owner is not None and owner != ignore_robot

    def is_edge_reserved(
        self,
        t: int,
        src: tuple[int, int],
        dst: tuple[int, int],
        ignore_robot: Optional[str] = None,
    ) -> bool:
        # Reject if another robot traverses the exact same edge OR the reverse edge (swap).
        same_owner = self._edges.get((t, src[0], src[1], dst[0], dst[1]))
        if same_owner is not None and same_owner != ignore_robot:
            return True
        rev_owner = self._edges.get((t, dst[0], dst[1], src[0], src[1]))
        return rev_owner is not None and rev_owner != ignore_robot


def compute_robot_priority_key(
    robot: Robot,
    task: Optional[RobotTask],
) -> tuple[float, int, int, str]:
    """
    Higher tuple sorts earlier (use reverse=True or negate numeric values).

    Anti-starvation aging guarantees waiting robots overtake newly dispatched ones:
    effective_score = task_priority_weight + aging_boost + carrying_bonus.
    """
    base_weight = float(PRIORITY_WEIGHT[task.priority]) if task else 0.0
    aging_boost = robot.consecutive_wait_ticks * 0.75
    carrying_bonus = 1.25 if robot.carrying_parcel_id is not None else 0.0
    active_bonus = 1 if robot.active_task_id is not None else 0
    return (-(base_weight + aging_boost + carrying_bonus), -active_bonus, -robot.consecutive_wait_ticks, robot.id)


def detect_wait_for_cycles(
    robots: dict[str, Robot],
    desired_next: dict[str, tuple[int, int]],
) -> list[list[str]]:
    """
    Build a directed wait-for graph (A -> B if A's desired next cell is occupied by B)
    and return all simple cycles representing potential deadlocks.
    """
    pos_to_robot = {(r.row, r.col): rid for rid, r in robots.items()}
    graph: dict[str, Optional[str]] = {}
    for rid, target in desired_next.items():
        robot = robots[rid]
        if target == (robot.row, robot.col):
            continue
        occupant = pos_to_robot.get(target)
        if occupant is not None and occupant != rid:
            graph[rid] = occupant

    visited: set[str] = set()
    cycles: list[list[str]] = []

    for start in sorted(graph.keys()):
        if start in visited:
            continue
        path: list[str] = []
        path_index: dict[str, int] = {}
        cur: Optional[str] = start
        while cur is not None:
            if cur in path_index:
                cycle = path[path_index[cur] :]
                # Deduplicate rotations by sorting tuple signature
                cycles.append(cycle)
                break
            if cur in visited:
                break
            visited.add(cur)
            path_index[cur] = len(path)
            path.append(cur)
            cur = graph.get(cur)

    # Deduplicate by frozenset
    unique_cycles: list[list[str]] = []
    seen_sets: set[frozenset[str]] = set()
    for c in cycles:
        fs = frozenset(c)
        if fs not in seen_sets:
            seen_sets.add(fs)
            unique_cycles.append(sorted(c))
    return unique_cycles


def find_yield_cell(
    grid: WarehouseGrid,
    robot: Robot,
    avoid_cells: set[tuple[int, int]],
    occupied_cells: set[tuple[int, int]],
) -> Optional[tuple[int, int]]:
    """
    BFS for the nearest walkable side-cell not on a higher-priority robot's corridor
    and not currently occupied by another robot. Used to break narrow-aisle deadlocks.
    """
    start = (robot.row, robot.col)
    visited: set[tuple[int, int]] = {start}
    queue: deque[tuple[int, int, int]] = deque([(start[0], start[1], 0)])

    while queue:
        r, c, dist = queue.popleft()
        if dist > 6:
            break
        if dist > 0 and (r, c) not in avoid_cells and (r, c) not in occupied_cells:
            return (r, c)
        for nr, nc in grid.neighbors(r, c):
            if (nr, nc) not in visited and (nr, nc) not in occupied_cells:
                visited.add((nr, nc))
                queue.append((nr, nc, dist + 1))
    return None


def verify_and_resolve_step_safety(
    current_positions: dict[str, tuple[int, int]],
    proposed_positions: dict[str, tuple[int, int]],
    priority_order: list[str],
    grid: WarehouseGrid,
) -> tuple[dict[str, tuple[int, int]], int, int, list[str]]:
    """
    Independent hard safety barrier run BEFORE committing every simulation tick.

    Returns:
      (safe_positions, vertex_conflicts_prevented, swaps_prevented, held_robot_ids)
    """
    safe: dict[str, tuple[int, int]] = dict(proposed_positions)
    vertex_prevented = 0
    swaps_prevented = 0
    held_robots: set[str] = set()

    # Clamp any illegal/blocked proposal to stay in place first.
    for rid, dst in list(safe.items()):
        if not grid.is_walkable(*dst):
            safe[rid] = current_positions[rid]
            held_robots.add(rid)

    # Iteratively hold lower-priority conflicting robots until zero invariants fail.
    rank = {rid: idx for idx, rid in enumerate(priority_order)}
    max_iters = max(4, len(safe) * 3)
    for _ in range(max_iters):
        changed = False

        # 1. Edge / swap check: A -> B and B -> A in the same tick.
        rids = sorted(safe.keys(), key=lambda r: rank.get(r, 999))
        for i in range(len(rids)):
            a = rids[i]
            for j in range(i + 1, len(rids)):
                b = rids[j]
                if (
                    current_positions[a] != safe[a]
                    and current_positions[b] != safe[b]
                    and current_positions[a] == safe[b]
                    and current_positions[b] == safe[a]
                ):
                    # Hold BOTH robots in place on an emergency swap detection.
                    safe[a] = current_positions[a]
                    safe[b] = current_positions[b]
                    held_robots.update([a, b])
                    swaps_prevented += 1
                    changed = True

        # 2. Vertex check: two robots targeting same cell.
        by_cell: dict[tuple[int, int], list[str]] = {}
        for rid in rids:
            by_cell.setdefault(safe[rid], []).append(rid)
        for cell, occupants in by_cell.items():
            if len(occupants) > 1:
                # Whoever ALREADY sits in this cell keeps it; otherwise highest priority wins.
                staying = [rid for rid in occupants if current_positions[rid] == cell]
                winner = staying[0] if staying else occupants[0]
                for rid in occupants:
                    if rid != winner and safe[rid] != current_positions[rid]:
                        safe[rid] = current_positions[rid]
                        held_robots.add(rid)
                        vertex_prevented += 1
                        changed = True

        if not changed:
            break

    # Final assertion guarantees invariant never silently breaks.
    seen_cells: set[tuple[int, int]] = set()
    for rid, cell in safe.items():
        if cell in seen_cells:
            raise RuntimeError(f"SAFETY INVARIANT VIOLATION: duplicate cell {cell} for {rid}")
        seen_cells.add(cell)

    rids = list(safe.keys())
    for i in range(len(rids)):
        for j in range(i + 1, len(rids)):
            a, b = rids[i], rids[j]
            if (
                current_positions[a] != safe[a]
                and current_positions[a] == safe[b]
                and current_positions[b] == safe[a]
            ):
                raise RuntimeError(f"SAFETY INVARIANT VIOLATION: position swap {a} <-> {b}")

    return safe, vertex_prevented, swaps_prevented, sorted(held_robots)


def is_active_moving_state(state: RobotState) -> bool:
    return state in {
        RobotState.MOVING_TO_PICKUP,
        RobotState.MOVING_TO_DESTINATION,
        RobotState.WAITING,
        RobotState.REROUTING,
    }
