import React from 'react';
import { Database, Server, ShieldCheck } from 'lucide-react';
import type { HealthResponse, WarehouseStateSnapshot } from '../../types/warehouse';
import { API_BASE_URL, resolveWsUrl } from '../../services/api';
import type { WsConnectionStatus } from '../../services/ws';

interface Props {
  snapshot: WarehouseStateSnapshot;
  health: HealthResponse | null;
  wsStatus: WsConnectionStatus;
  onSpeedChange: (tickMs: number) => void;
  onReset: () => void;
  onLaunchDemo: () => void;
}

export const SettingsView: React.FC<Props> = ({
  snapshot,
  health,
  wsStatus,
  onSpeedChange,
  onReset,
  onLaunchDemo,
}) => {
  return (
    <div className="h-full overflow-y-auto p-6">
      <h2 className="text-xl font-bold text-white">System Settings &amp; Diagnostics</h2>
      <p className="mt-1 text-xs text-slate-400">
        Connection diagnostics, simulation timing, and active safety guarantees.
      </p>

      <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="industrial-panel rounded-xl p-5">
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-cyan-300">
            <Server className="h-4 w-4" /> Backend Connectivity
          </div>
          <dl className="space-y-2.5 text-xs">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">API Origin</dt>
              <dd className="font-mono text-slate-200">{API_BASE_URL || '(same-origin proxy)'}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">WebSocket Endpoint</dt>
              <dd className="truncate font-mono text-slate-200">{resolveWsUrl()}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">WS Status</dt>
              <dd className="font-mono uppercase text-emerald-300">{wsStatus}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Health Check</dt>
              <dd className="font-mono text-emerald-300">{health?.status || 'pending'}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Environment</dt>
              <dd className="font-mono text-slate-200">{health?.environment || 'unknown'}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="flex items-center gap-1 text-slate-400">
                <Database className="h-3.5 w-3.5" /> Persistent DB
              </dt>
              <dd className="font-mono text-slate-200">
                {health?.db_enabled ? 'Connected' : 'In-memory fallback'}
              </dd>
            </div>
          </dl>
        </div>

        <div className="industrial-panel rounded-xl p-5">
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-300">
            <ShieldCheck className="h-4 w-4" /> Simulation Controls &amp; Safety
          </div>
          <div className="space-y-4">
            <div>
              <div className="mb-1 flex justify-between text-xs">
                <span className="text-slate-300">Tick Interval</span>
                <span className="font-mono text-cyan-300">{snapshot.tick_ms} ms</span>
              </div>
              <input
                type="range"
                min={150}
                max={1500}
                step={50}
                value={snapshot.tick_ms}
                onChange={(e) => onSpeedChange(Number(e.target.value))}
                className="w-full cursor-pointer accent-cyan-400"
              />
            </div>
            <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/10 p-3 text-[11px] text-emerald-100">
              <ul className="space-y-1">
                <li>• Same-cell vertex collision lock: ENABLED</li>
                <li>• Head-on edge swap prevention: ENABLED</li>
                <li>• Anti-starvation aging priority boost: ENABLED</li>
                <li>• Strict parcel pickup custody validation: ENABLED</li>
                <li>• Dynamic A* rerouting on obstacle drop: ENABLED</li>
              </ul>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={onLaunchDemo}
                className="rounded-lg bg-amber-500/20 px-3 py-2 text-xs font-semibold text-amber-200 ring-1 ring-amber-400/40 hover:bg-amber-500/30"
              >
                Launch Demo Scenario
              </button>
              <button
                type="button"
                onClick={onReset}
                className="rounded-lg border border-slate-700 bg-obsidian-800 px-3 py-2 text-xs text-slate-200 hover:bg-slate-700"
              >
                Reset Warehouse
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
