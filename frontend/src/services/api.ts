import type {
  HealthResponse,
  ObstacleType,
  ParsedCommand,
  ReplayFrame,
  SimulationEvent,
  TaskPriority,
  WarehouseStateSnapshot,
} from '../types/warehouse';

const envBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim().replace(/\/+$/, '');
export const API_BASE_URL = envBase || '';

export function resolveWsUrl(): string {
  const explicit = (import.meta.env.VITE_WS_URL as string | undefined)?.trim();
  if (explicit) return explicit;
  if (API_BASE_URL) {
    return `${API_BASE_URL.replace(/^http/i, 'ws')}/ws`;
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/ws`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 12000);
  try {
    const res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
      signal: controller.signal,
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        if (body && typeof body.detail === 'string') detail = body.detail;
      } catch {
        // keep status text
      }
      throw new Error(detail);
    }
    return (await res.json()) as T;
  } finally {
    window.clearTimeout(timeout);
  }
}

export const api = {
  health: () => request<HealthResponse>('/api/health'),
  getState: () => request<WarehouseStateSnapshot>('/api/state'),
  start: () => request<WarehouseStateSnapshot>('/api/simulation/start', { method: 'POST' }),
  pause: () => request<WarehouseStateSnapshot>('/api/simulation/pause', { method: 'POST' }),
  reset: () => request<WarehouseStateSnapshot>('/api/simulation/reset', { method: 'POST' }),
  step: (count = 1) =>
    request<WarehouseStateSnapshot>('/api/simulation/step', {
      method: 'POST',
      body: JSON.stringify({ count }),
    }),
  setSpeed: (tick_ms: number) =>
    request<WarehouseStateSnapshot>('/api/simulation/speed', {
      method: 'POST',
      body: JSON.stringify({ tick_ms }),
    }),
  launchDemo: () => request<WarehouseStateSnapshot>('/api/scenarios/demo', { method: 'POST' }),
  createTask: (payload: {
    kind: 'PICKUP_DELIVER' | 'MOVE';
    robot_id?: string | null;
    parcel_id?: string | null;
    pickup_row?: number | null;
    pickup_col?: number | null;
    destination_row: number;
    destination_col: number;
    destination_label?: string;
    priority: TaskPriority;
  }) =>
    request<{ task: unknown; state: WarehouseStateSnapshot }>('/api/tasks', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  cancelTask: (taskId: string) =>
    request<{ cancelled: boolean }>(`/api/tasks/${encodeURIComponent(taskId)}`, {
      method: 'DELETE',
    }),
  redirectRobot: (robotId: string, destination_row: number, destination_col: number, destination_label = '') =>
    request<{ task: unknown }>(`/api/robots/${encodeURIComponent(robotId)}/redirect`, {
      method: 'POST',
      body: JSON.stringify({ destination_row, destination_col, destination_label }),
    }),
  addObstacle: (row: number, col: number, obstacle_type: ObstacleType = 'PALLET', label = '') =>
    request<{ obstacle: unknown; affected_robots: string[]; state: WarehouseStateSnapshot }>('/api/obstacles', {
      method: 'POST',
      body: JSON.stringify({ row, col, obstacle_type, label }),
    }),
  removeObstacle: (row: number, col: number) =>
    request<{ removed: unknown; resumed_robots: string[]; state: WarehouseStateSnapshot }>(
      `/api/obstacles/${row}/${col}`,
      { method: 'DELETE' },
    ),
  clearObstacles: () =>
    request<{ removed_count: number; state: WarehouseStateSnapshot }>('/api/obstacles/clear', {
      method: 'POST',
    }),
  sendCommand: (text: string, execute = true, confirmed = false) =>
    request<{ command: ParsedCommand; state: WarehouseStateSnapshot }>('/api/commands', {
      method: 'POST',
      body: JSON.stringify({ text, execute, confirmed }),
    }),
  getEvents: (params?: { limit?: number; event_type?: string; robot_id?: string }) => {
    const q = new URLSearchParams();
    if (params?.limit) q.set('limit', String(params.limit));
    if (params?.event_type) q.set('event_type', params.event_type);
    if (params?.robot_id) q.set('robot_id', params.robot_id);
    const qs = q.toString();
    return request<SimulationEvent[]>(`/api/events${qs ? `?${qs}` : ''}`);
  },
  getReplay: () => request<ReplayFrame[]>('/api/replay'),
};
