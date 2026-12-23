export const CELL_SIZE = 2.0;

export function gridToWorld(
  row: number,
  col: number,
  rows: number,
  cols: number,
): [number, number] {
  const x = (col - (cols - 1) / 2) * CELL_SIZE;
  const z = (row - (rows - 1) / 2) * CELL_SIZE;
  return [x, z];
}

export function worldToGrid(
  x: number,
  z: number,
  rows: number,
  cols: number,
): { row: number; col: number } {
  const col = Math.round(x / CELL_SIZE + (cols - 1) / 2);
  const row = Math.round(z / CELL_SIZE + (rows - 1) / 2);
  return { row, col };
}

export const STATE_COLORS: Record<string, string> = {
  IDLE: '#38bdf8',
  TASK_ASSIGNED: '#22d3ee',
  MOVING_TO_PICKUP: '#06b6d4',
  PICKING_UP: '#fbbf24',
  MOVING_TO_DESTINATION: '#10b981',
  DELIVERING: '#34d399',
  COMPLETED: '#22c55e',
  WAITING: '#f59e0b',
  REROUTING: '#a855f7',
  BLOCKED: '#ef4444',
  ERROR: '#dc2626',
};
