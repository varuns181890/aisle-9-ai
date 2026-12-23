export type RobotState =
  | 'IDLE'
  | 'TASK_ASSIGNED'
  | 'MOVING_TO_PICKUP'
  | 'PICKING_UP'
  | 'MOVING_TO_DESTINATION'
  | 'DELIVERING'
  | 'COMPLETED'
  | 'WAITING'
  | 'REROUTING'
  | 'BLOCKED'
  | 'ERROR';

export type ParcelState = 'AT_PICKUP' | 'ASSIGNED' | 'CARRIED' | 'DELIVERED';
export type TaskStatus = 'PENDING' | 'ASSIGNED' | 'IN_PROGRESS' | 'COMPLETED' | 'BLOCKED' | 'CANCELLED' | 'FAILED';
export type TaskPriority = 'LOW' | 'NORMAL' | 'HIGH' | 'CRITICAL';
export type ObstacleType = 'RACK' | 'PILLAR' | 'PALLET' | 'SPILL' | 'CONES' | 'BARRIER';
export type SimulationStatus = 'READY' | 'RUNNING' | 'PAUSED' | 'COMPLETED';

export type CameraMode = 'overhead' | 'manager' | 'free' | 'follow';

export type NavSection =
  | 'live'
  | 'fleet'
  | 'tasks'
  | 'commands'
  | 'obstacles'
  | 'analytics'
  | 'events'
  | 'settings';

export interface Station {
  id: string;
  name: string;
  short_code: string;
  row: number;
  col: number;
  kind: 'PACKING' | 'ZONE' | 'CHARGING';
  color: string;
}

export interface AisleLabel {
  label: string;
  row: number;
  col: number;
  highlight?: boolean;
}

export interface Obstacle {
  id: string;
  row: number;
  col: number;
  obstacle_type: ObstacleType;
  dynamic: boolean;
  label: string;
  created_at: string;
}

export interface Parcel {
  id: string;
  label: string;
  pickup_row: number;
  pickup_col: number;
  current_row: number;
  current_col: number;
  destination_station_id: string | null;
  state: ParcelState;
  carried_by: string | null;
  delivered_at_step: number | null;
  weight_kg: number;
  color: string;
}

export interface RobotTask {
  id: string;
  kind: 'PICKUP_DELIVER' | 'MOVE';
  robot_id: string | null;
  parcel_id: string | null;
  pickup_row: number | null;
  pickup_col: number | null;
  destination_row: number;
  destination_col: number;
  destination_label: string;
  priority: TaskPriority;
  status: TaskStatus;
  created_at_step: number;
  assigned_at_step: number | null;
  picked_up_at_step: number | null;
  completed_at_step: number | null;
  estimated_optimal_steps: number;
  actual_steps: number;
  wait_steps: number;
  reroute_count: number;
  blocked_reason: string | null;
  created_at: string;
}

export interface Robot {
  id: string;
  name: string;
  row: number;
  col: number;
  prev_row: number;
  prev_col: number;
  heading: number;
  state: RobotState;
  active_task_id: string | null;
  carrying_parcel_id: string | null;
  planned_path: number[][];
  total_steps: number;
  active_steps: number;
  wait_ticks: number;
  consecutive_wait_ticks: number;
  completed_deliveries: number;
  reroute_count: number;
  deadlock_recoveries: number;
  battery_pct: number;
  accent_color: string;
  status_message: string;
  last_blocked_reason: string | null;
}

export interface SimulationEvent {
  id: number;
  step: number;
  timestamp: string;
  event_type: string;
  robot_id: string | null;
  task_id: string | null;
  parcel_id: string | null;
  severity: 'INFO' | 'SUCCESS' | 'WARNING' | 'ERROR';
  message: string;
  details: Record<string, unknown>;
}

export interface PerRobotMetric {
  id: string;
  name: string;
  state: RobotState;
  total_steps: number;
  wait_ticks: number;
  completed_deliveries: number;
  reroute_count: number;
  deadlock_recoveries: number;
  battery_pct: number;
  utilization_pct: number;
}

export interface AnalyticsSummary {
  total_robots: number;
  active_robots: number;
  idle_robots: number;
  waiting_robots: number;
  blocked_robots: number;
  completed_deliveries: number;
  pending_tasks: number;
  active_tasks: number;
  blocked_tasks: number;
  total_steps: number;
  warehouse_utilization_pct: number;
  avg_task_completion_steps: number;
  total_waiting_steps: number;
  avg_waiting_steps: number;
  route_efficiency_pct: number;
  collision_count: number;
  swap_prevented_count: number;
  conflict_avoided_count: number;
  deadlock_detected_count: number;
  deadlock_resolved_count: number;
  reroute_count: number;
  blocked_route_count: number;
  dynamic_obstacle_count: number;
  simulation_status: SimulationStatus;
  per_robot: PerRobotMetric[];
}

export interface ParsedCommand {
  raw_text: string;
  sanitized_text: string;
  intent: string;
  valid: boolean;
  executed: boolean;
  confirmation_required: boolean;
  robot_id: string | null;
  parcel_id: string | null;
  pickup: { row: number; col: number } | null;
  destination: { row: number; col: number } | null;
  destination_label: string | null;
  obstacle_cell: { row: number; col: number } | null;
  obstacle_type: ObstacleType | null;
  priority: TaskPriority;
  route_preview: number[][];
  route_distance: number | null;
  explanation: string;
  errors: string[];
  warnings: string[];
  structured_task: Record<string, unknown> | null;
  timestamp: string;
}

export interface ReplayFrame {
  step: number;
  robots: Array<{
    id: string;
    row: number;
    col: number;
    state: RobotState;
    carrying_parcel_id: string | null;
    total_steps: number;
  }>;
  parcels: Array<{
    id: string;
    row: number;
    col: number;
    state: ParcelState;
  }>;
  dynamic_obstacles: Array<{
    id: string;
    row: number;
    col: number;
    type: ObstacleType;
  }>;
  completed_deliveries: number;
  event_ids: number[];
}

export interface WarehouseStateSnapshot {
  rows: number;
  cols: number;
  step: number;
  status: SimulationStatus;
  tick_ms: number;
  demo_active: boolean;
  demo_phase: string;
  stations: Station[];
  aisle_labels: AisleLabel[];
  obstacles: Obstacle[];
  parcels: Parcel[];
  robots: Robot[];
  tasks: RobotTask[];
  analytics: AnalyticsSummary;
  recent_events: SimulationEvent[];
  last_command_feedback: ParsedCommand | null;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  simulation_status: string;
  step: number;
  robots: number;
  ws_clients: number;
  db_enabled: boolean;
}
