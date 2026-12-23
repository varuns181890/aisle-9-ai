import React from 'react';
import { BatteryCharging, Bot, Compass, Crosshair, Package, Route, Timer } from 'lucide-react';
import type { WarehouseStateSnapshot } from '../../types/warehouse';
import { STATE_COLORS } from '../Three/coords';

interface Props {
  snapshot: WarehouseStateSnapshot;
  onFollowRobot: (robotId: string) => void;
  onRedirect: (robotId: string, row: number, col: number, label: string) => void;
}

export const RobotFleetView: React.FC<Props> = ({ snapshot, onFollowRobot, onRedirect }) => {
  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white">Autonomous Robot Fleet</h2>
          <p className="text-xs text-slate-400">
            Real-time state machines, battery telemetry, routes, and task custody across {snapshot.robots.length} AMRs.
          </p>
        </div>
        <div className="flex gap-2 font-mono text-xs">
          <span className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3 py-1.5 text-cyan-200">
            Active: {snapshot.analytics.active_robots}
          </span>
          <span className="rounded-lg border border-slate-700 bg-obsidian-850 px-3 py-1.5 text-slate-300">
            Idle: {snapshot.analytics.idle_robots}
          </span>
          <span className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-1.5 text-amber-200">
            Waiting: {snapshot.analytics.waiting_robots}
          </span>
          <span className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-1.5 text-red-200">
            Blocked: {snapshot.analytics.blocked_robots}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {snapshot.robots.map((robot) => {
          const color = STATE_COLORS[robot.state] || robot.accent_color;
          const activeTask = snapshot.tasks.find((t) => t.id === robot.active_task_id);
          return (
            <div key={robot.id} className="industrial-panel rounded-xl p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div
                    className="flex h-11 w-11 items-center justify-center rounded-xl border"
                    style={{
                      backgroundColor: `${robot.accent_color}1f`,
                      borderColor: `${robot.accent_color}66`,
                      color: robot.accent_color,
                    }}
                  >
                    <Bot className="h-6 w-6" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-base font-bold text-white">{robot.id}</span>
                      <span className="text-xs text-slate-400">{robot.name}</span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-300">{robot.status_message}</p>
                  </div>
                </div>
                <span
                  className="rounded-full border px-2.5 py-1 font-mono text-[10px] font-bold"
                  style={{
                    color,
                    borderColor: `${color}66`,
                    backgroundColor: `${color}1a`,
                  }}
                >
                  {robot.state}
                </span>
              </div>

              {/* Metrics grid */}
              <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                <div className="rounded-lg border border-slate-800 bg-obsidian-950/60 p-2.5">
                  <div className="flex items-center gap-1 text-[10px] text-slate-400">
                    <Compass className="h-3 w-3" /> Cell
                  </div>
                  <div className="mt-1 font-mono text-sm font-semibold text-white">
                    ({robot.row}, {robot.col})
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-obsidian-950/60 p-2.5">
                  <div className="flex items-center gap-1 text-[10px] text-slate-400">
                    <Route className="h-3 w-3" /> Steps
                  </div>
                  <div className="mt-1 font-mono text-sm font-semibold text-cyan-300">
                    {robot.total_steps}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-obsidian-950/60 p-2.5">
                  <div className="flex items-center gap-1 text-[10px] text-slate-400">
                    <Timer className="h-3 w-3" /> Wait Ticks
                  </div>
                  <div className="mt-1 font-mono text-sm font-semibold text-amber-300">
                    {robot.wait_ticks}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-obsidian-950/60 p-2.5">
                  <div className="flex items-center gap-1 text-[10px] text-slate-400">
                    <Package className="h-3 w-3" /> Delivered
                  </div>
                  <div className="mt-1 font-mono text-sm font-semibold text-emerald-300">
                    {robot.completed_deliveries}
                  </div>
                </div>
              </div>

              {/* Battery + carrying + reroutes */}
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
                <div className="flex items-center gap-2">
                  <BatteryCharging className="h-3.5 w-3.5 text-emerald-400" />
                  <div className="h-1.5 w-24 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className="h-full rounded-full bg-emerald-400"
                      style={{ width: `${Math.min(100, robot.battery_pct)}%` }}
                    />
                  </div>
                  <span className="font-mono text-[11px] text-slate-200">{robot.battery_pct}%</span>
                </div>
                <div className="font-mono text-[11px]">
                  Reroutes: <span className="text-violet-300">{robot.reroute_count}</span> · Deadlock
                  fixes: <span className="text-amber-300">{robot.deadlock_recoveries}</span>
                </div>
              </div>

              {activeTask && (
                <div className="mt-3 rounded-lg border border-slate-700/70 bg-obsidian-900 px-3 py-2 text-[11px]">
                  <span className="font-mono font-semibold text-cyan-300">{activeTask.id}</span>
                  <span className="mx-1.5 text-slate-600">|</span>
                  <span className="text-slate-300">
                    Target: {activeTask.destination_label} ({activeTask.destination_row},
                    {activeTask.destination_col})
                  </span>
                  {robot.carrying_parcel_id && (
                    <span className="ml-2 rounded bg-amber-500/20 px-1.5 py-0.5 font-mono text-[10px] text-amber-200">
                      Carrying {robot.carrying_parcel_id}
                    </span>
                  )}
                </div>
              )}

              {robot.last_blocked_reason && (
                <div className="mt-2 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-[11px] text-red-200">
                  <strong>Blocked:</strong> {robot.last_blocked_reason}
                </div>
              )}

              {/* Quick action buttons */}
              <div className="mt-4 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => onFollowRobot(robot.id)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500/20 px-3 py-1.5 text-[11px] font-semibold text-cyan-100 ring-1 ring-cyan-500/40 hover:bg-cyan-500/30"
                >
                  <Crosshair className="h-3.5 w-3.5" />
                  Follow in 3D
                </button>
                {snapshot.stations.map((st) => (
                  <button
                    key={st.id}
                    type="button"
                    onClick={() => onRedirect(robot.id, st.row, st.col, st.name)}
                    className="rounded-lg border border-slate-700 bg-obsidian-800 px-2.5 py-1.5 text-[11px] text-slate-300 hover:bg-slate-700"
                  >
                    Send → {st.short_code}
                  </button>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
