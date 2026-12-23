import React from 'react';
import type { WarehouseStateSnapshot } from '../../types/warehouse';

interface Props {
  snapshot: WarehouseStateSnapshot;
}

export const AnalyticsView: React.FC<Props> = ({ snapshot }) => {
  const { analytics } = snapshot;
  const maxSteps = Math.max(10, ...analytics.per_robot.map((r) => r.total_steps));

  const kpis = [
    { label: 'Total Robots', value: analytics.total_robots, tone: 'text-white' },
    { label: 'Parcels Delivered', value: analytics.completed_deliveries, tone: 'text-emerald-400' },
    { label: 'Simulation Steps', value: analytics.total_steps, tone: 'text-cyan-300' },
    { label: 'Warehouse Utilization', value: `${analytics.warehouse_utilization_pct}%`, tone: 'text-sky-300' },
    { label: 'Avg Completion Ticks', value: analytics.avg_task_completion_steps, tone: 'text-indigo-300' },
    { label: 'Avg Waiting Steps', value: analytics.avg_waiting_steps, tone: 'text-amber-300' },
    { label: 'Route Efficiency', value: `${analytics.route_efficiency_pct}%`, tone: 'text-emerald-300' },
    {
      label: 'Collisions',
      value: analytics.collision_count,
      tone: analytics.collision_count === 0 ? 'text-emerald-400' : 'text-red-400',
    },
    { label: 'Swaps Prevented', value: analytics.swap_prevented_count, tone: 'text-violet-300' },
    { label: 'Deadlocks Resolved', value: analytics.deadlock_resolved_count, tone: 'text-amber-300' },
    { label: 'Reroutes Triggered', value: analytics.reroute_count, tone: 'text-fuchsia-300' },
    { label: 'Blocked Routes', value: analytics.blocked_route_count, tone: analytics.blocked_route_count > 0 ? 'text-red-400' : 'text-slate-300' },
  ];

  return (
    <div className="h-full overflow-y-auto p-6">
      <h2 className="text-xl font-bold text-white">Simulation Analytics</h2>
      <p className="mt-1 text-xs text-slate-400">
        All metrics are computed live from the authoritative Python simulation engine — zero fabricated statistics.
      </p>

      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {kpis.map((kpi) => (
          <div key={kpi.label} className="industrial-panel rounded-xl p-4">
            <div className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
              {kpi.label}
            </div>
            <div className={`mt-1.5 font-mono text-2xl font-bold ${kpi.tone}`}>{kpi.value}</div>
          </div>
        ))}
      </div>

      {/* Per-robot Steps vs Wait Comparison Chart (clean responsive SVG bars) */}
      <div className="mt-6 grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="industrial-panel rounded-xl p-5">
          <h3 className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-300">
            Steps Taken per Robot
          </h3>
          <div className="space-y-4">
            {analytics.per_robot.map((r) => {
              const pct = Math.round((r.total_steps / maxSteps) * 100);
              return (
                <div key={r.id}>
                  <div className="mb-1 flex justify-between font-mono text-xs">
                    <span className="text-slate-200">
                      {r.id} · {r.name}
                    </span>
                    <span className="text-cyan-300">
                      {r.total_steps} steps ({r.completed_deliveries} deliv.)
                    </span>
                  </div>
                  <div className="h-3 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-cyan-500 to-emerald-400 transition-all duration-300"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="industrial-panel rounded-xl p-5">
          <h3 className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-300">
            Utilization &amp; Waiting Breakdown
          </h3>
          <div className="space-y-4">
            {analytics.per_robot.map((r) => (
              <div key={r.id}>
                <div className="mb-1 flex justify-between font-mono text-xs">
                  <span className="text-slate-200">{r.id}</span>
                  <span className="text-slate-400">
                    Util <strong className="text-sky-300">{r.utilization_pct}%</strong> · Wait{' '}
                    <strong className="text-amber-300">{r.wait_ticks}t</strong> · Reroutes{' '}
                    <strong className="text-violet-300">{r.reroute_count}</strong>
                  </span>
                </div>
                <div className="h-3 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-sky-500 to-indigo-400 transition-all duration-300"
                    style={{ width: `${Math.min(100, r.utilization_pct)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
