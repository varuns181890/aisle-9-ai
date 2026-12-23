"""Domain models, enums, and validated API schemas for AISLE 9 AI."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class RobotState(str, Enum):
    IDLE = "IDLE"
    TASK_ASSIGNED = "TASK_ASSIGNED"
    MOVING_TO_PICKUP = "MOVING_TO_PICKUP"
    PICKING_UP = "PICKING_UP"
    MOVING_TO_DESTINATION = "MOVING_TO_DESTINATION"
    DELIVERING = "DELIVERING"
    COMPLETED = "COMPLETED"
    WAITING = "WAITING"
    REROUTING = "REROUTING"
    BLOCKED = "BLOCKED"
    ERROR = "ERROR"


class ParcelState(str, Enum):
    AT_PICKUP = "AT_PICKUP"
    ASSIGNED = "ASSIGNED"
    CARRIED = "CARRIED"
    DELIVERED = "DELIVERED"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class TaskPriority(str, Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


PRIORITY_WEIGHT: dict[TaskPriority, int] = {
    TaskPriority.LOW: 0,
    TaskPriority.NORMAL: 1,
    TaskPriority.HIGH: 2,
    TaskPriority.CRITICAL: 3,
}


class ObstacleType(str, Enum):
    RACK = "RACK"
    PILLAR = "PILLAR"
    PALLET = "PALLET"
    SPILL = "SPILL"
    CONES = "CONES"
    BARRIER = "BARRIER"


class EventType(str, Enum):
    SIMULATION_STARTED = "SIMULATION_STARTED"
    SIMULATION_PAUSED = "SIMULATION_PAUSED"
    SIMULATION_RESET = "SIMULATION_RESET"
    DEMO_STARTED = "DEMO_STARTED"
    TASK_CREATED = "TASK_CREATED"
    TASK_ASSIGNED = "TASK_ASSIGNED"
    TASK_COMPLETED = "TASK_COMPLETED"
    TASK_CANCELLED = "TASK_CANCELLED"
    ROBOT_MOVING = "ROBOT_MOVING"
    PARCEL_COLLECTED = "PARCEL_COLLECTED"
    PARCEL_DELIVERED = "PARCEL_DELIVERED"
    OBSTACLE_ADDED = "OBSTACLE_ADDED"
    OBSTACLE_REMOVED = "OBSTACLE_REMOVED"
    OBSTACLE_DETECTED = "OBSTACLE_DETECTED"
    ROUTE_RECALCULATED = "ROUTE_RECALCULATED"
    ROUTE_BLOCKED = "ROUTE_BLOCKED"
    ROBOT_WAITING = "ROBOT_WAITING"
    ROBOT_REDIRECTED = "ROBOT_REDIRECTED"
    CONFLICT_AVOIDED = "CONFLICT_AVOIDED"
    DEADLOCK_DETECTED = "DEADLOCK_DETECTED"
    DEADLOCK_RESOLVED = "DEADLOCK_RESOLVED"
    COMMAND_RECEIVED = "COMMAND_RECEIVED"
    COMMAND_REJECTED = "COMMAND_REJECTED"
    COMMAND_EXECUTED = "COMMAND_EXECUTED"
    SAFETY_INVARIANT_HELD = "SAFETY_INVARIANT_HELD"


class SimulationStatus(str, Enum):
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"


class GridCell(BaseModel):
    row: int = Field(..., ge=0)
    col: int = Field(..., ge=0)

    def as_tuple(self) -> tuple[int, int]:
        return (self.row, self.col)


class Obstacle(BaseModel):
    id: str
    row: int
    col: int
    obstacle_type: ObstacleType
    dynamic: bool = True
    label: str = ""
    created_at: str = Field(default_factory=utc_now_iso)


class Station(BaseModel):
    id: str
    name: str
    short_code: str
    row: int
    col: int
    kind: Literal["PACKING", "ZONE", "CHARGING"] = "PACKING"
    color: str = "#22c55e"


class Parcel(BaseModel):
    id: str
    label: str
    pickup_row: int
    pickup_col: int
    current_row: int
    current_col: int
    destination_station_id: Optional[str] = None
    state: ParcelState = ParcelState.AT_PICKUP
    carried_by: Optional[str] = None
    delivered_at_step: Optional[int] = None
    weight_kg: float = 4.5
    color: str = "#d97706"


class RobotTask(BaseModel):
    id: str
    kind: Literal["PICKUP_DELIVER", "MOVE"] = "PICKUP_DELIVER"
    robot_id: Optional[str] = None
    parcel_id: Optional[str] = None
    pickup_row: Optional[int] = None
    pickup_col: Optional[int] = None
    destination_row: int
    destination_col: int
    destination_label: str = ""
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    created_at_step: int = 0
    assigned_at_step: Optional[int] = None
    picked_up_at_step: Optional[int] = None
    completed_at_step: Optional[int] = None
    estimated_optimal_steps: int = 0
    actual_steps: int = 0
    wait_steps: int = 0
    reroute_count: int = 0
    blocked_reason: Optional[str] = None
    created_at: str = Field(default_factory=utc_now_iso)


class Robot(BaseModel):
    id: str
    name: str
    row: int
    col: int
    prev_row: int
    prev_col: int
    heading: float = 0.0  # radians (0 = +Z/south, pi = -Z/north)
    state: RobotState = RobotState.IDLE
    active_task_id: Optional[str] = None
    carrying_parcel_id: Optional[str] = None
    planned_path: list[list[int]] = Field(default_factory=list)
    total_steps: int = 0
    active_steps: int = 0
    wait_ticks: int = 0
    consecutive_wait_ticks: int = 0
    completed_deliveries: int = 0
    reroute_count: int = 0
    deadlock_recoveries: int = 0
    battery_pct: float = 100.0
    accent_color: str = "#06b6d4"
    status_message: str = "Standby"
    last_blocked_reason: Optional[str] = None
    dwell_remaining: int = 0
    pending_yield_cell: Optional[list[int]] = None
    optimal_steps_accum: int = 0
    actual_delivery_steps_accum: int = 0


class SimulationEvent(BaseModel):
    id: int
    step: int
    timestamp: str = Field(default_factory=utc_now_iso)
    event_type: EventType
    robot_id: Optional[str] = None
    task_id: Optional[str] = None
    parcel_id: Optional[str] = None
    severity: Literal["INFO", "SUCCESS", "WARNING", "ERROR"] = "INFO"
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class AnalyticsSummary(BaseModel):
    total_robots: int
    active_robots: int
    idle_robots: int
    waiting_robots: int
    blocked_robots: int
    completed_deliveries: int
    pending_tasks: int
    active_tasks: int
    blocked_tasks: int
    total_steps: int
    warehouse_utilization_pct: float
    avg_task_completion_steps: float
    total_waiting_steps: int
    avg_waiting_steps: float
    route_efficiency_pct: float
    collision_count: int
    swap_prevented_count: int
    conflict_avoided_count: int
    deadlock_detected_count: int
    deadlock_resolved_count: int
    reroute_count: int
    blocked_route_count: int
    dynamic_obstacle_count: int
    simulation_status: SimulationStatus
    per_robot: list[dict[str, Any]] = Field(default_factory=list)


class CommandIntentType(str, Enum):
    PICKUP_DELIVER = "PICKUP_DELIVER"
    MOVE_ROBOT = "MOVE_ROBOT"
    ADD_OBSTACLE = "ADD_OBSTACLE"
    REMOVE_OBSTACLE = "REMOVE_OBSTACLE"
    STOP_ALL = "STOP_ALL"
    RESUME_ALL = "RESUME_ALL"
    REDIRECT_ROBOT = "REDIRECT_ROBOT"
    FIND_ROUTE = "FIND_ROUTE"
    RUN_DEMO = "RUN_DEMO"
    RESET_WAREHOUSE = "RESET_WAREHOUSE"
    UNKNOWN = "UNKNOWN"


class ParsedCommand(BaseModel):
    raw_text: str
    sanitized_text: str
    intent: CommandIntentType
    valid: bool
    executed: bool = False
    confirmation_required: bool = False
    robot_id: Optional[str] = None
    parcel_id: Optional[str] = None
    pickup: Optional[GridCell] = None
    destination: Optional[GridCell] = None
    destination_label: Optional[str] = None
    obstacle_cell: Optional[GridCell] = None
    obstacle_type: Optional[ObstacleType] = None
    priority: TaskPriority = TaskPriority.NORMAL
    route_preview: list[list[int]] = Field(default_factory=list)
    route_distance: Optional[int] = None
    explanation: str = ""
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    structured_task: Optional[dict[str, Any]] = None
    timestamp: str = Field(default_factory=utc_now_iso)


class ReplayFrame(BaseModel):
    step: int
    robots: list[dict[str, Any]]
    parcels: list[dict[str, Any]]
    dynamic_obstacles: list[dict[str, Any]]
    completed_deliveries: int
    event_ids: list[int] = Field(default_factory=list)


class WarehouseStateSnapshot(BaseModel):
    rows: int
    cols: int
    step: int
    status: SimulationStatus
    tick_ms: int
    demo_active: bool
    demo_phase: str
    stations: list[Station]
    aisle_labels: list[dict[str, Any]]
    obstacles: list[Obstacle]
    parcels: list[Parcel]
    robots: list[Robot]
    tasks: list[RobotTask]
    analytics: AnalyticsSummary
    recent_events: list[SimulationEvent]
    last_command_feedback: Optional[ParsedCommand] = None


# ---- API Request Schemas ----


class CreateTaskRequest(BaseModel):
    kind: Literal["PICKUP_DELIVER", "MOVE"] = "PICKUP_DELIVER"
    robot_id: Optional[str] = None
    parcel_id: Optional[str] = None
    pickup_row: Optional[int] = Field(default=None, ge=0)
    pickup_col: Optional[int] = Field(default=None, ge=0)
    destination_row: int = Field(..., ge=0)
    destination_col: int = Field(..., ge=0)
    destination_label: str = ""
    priority: TaskPriority = TaskPriority.NORMAL


class RedirectTaskRequest(BaseModel):
    destination_row: int = Field(..., ge=0)
    destination_col: int = Field(..., ge=0)
    destination_label: str = ""


class AddObstacleRequest(BaseModel):
    row: int = Field(..., ge=0)
    col: int = Field(..., ge=0)
    obstacle_type: ObstacleType = ObstacleType.PALLET
    label: str = ""


class CommandRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=300)
    execute: bool = True
    confirmed: bool = False


class SpeedRequest(BaseModel):
    tick_ms: int = Field(..., ge=120, le=2500)


class StepRequest(BaseModel):
    count: int = Field(default=1, ge=1, le=50)
