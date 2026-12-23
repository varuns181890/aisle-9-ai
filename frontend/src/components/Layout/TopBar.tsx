import React from 'react';
import {
  CheckCircle2,
  Pause,
  Play,
  Radio,
  RotateCcw,
  Sparkles,
  StepForward,
  WifiOff,
} from 'lucide-react';
import type { WarehouseStateSnapshot } from '../../types/warehouse';
import type { WsConnectionStatus } from '../../services/ws';

interface Props {
  snapshot: WarehouseStateSnapshot;
  wsStatus: WsConnectionStatus;
  busy: boolean;
  onStart: () => void;
  onPause: () => void;
  onStep: () => void;
  onReset: () => void;
  onLaunchDemo: () => void;
  onSpeedChange: (tickMs: number) => void;
}

export const TopBar: React.FC<Props> = ({
  snapshot,
  wsStatus,
  busy,
  onStart,
  onPause,
  onStep,
  onReset,
  onLaunchDemo,
  onSpeedChange,
}) => {
  const { analytics, status, step, tick_ms } = snapshot;
  const isRunning = status === 'RUNNING';

  const connColor =
    wsStatus === 'connected'
      ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300'
      : wsStatus === 'reconnecting' || wsStatus === 'connecting'
      ? 'border-amber-500/35 bg-amber-500/10 text-amber-300'
      : 'border-red-500/35 bg-red-500/10 text-red-300';

  return (
    <header className="flex h-16 shrink-0 items-center justify-between gap-4 border-b border-slate-800/80 bg-obsidian-900/95 px-4">
      {/* Live compact KPIs */}
      <div className="flex items-center gap-3 overflow-x-auto">
        <div className="flex items-center gap-2 rounded-lg border border-slate-700/70 bg-obsidian-850 px-3 py-1.5">
          <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400">Step</span>
          <span className="font-mono text-sm font-bold text-white">{step}</span>
        </div>
        <div className="flex items-center gap-2 rounded-lg border border-slate-700/70 bg-obsidian-850 px-3 py-1.5">
          <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400">Delivered</span>
          <span className="font-mono text-sm font-bold text-emerald-400">
            {analytics.completed_deliveries}
          </span>
        </div>
        <div className="flex items-center gap-2 rounded-lg border border-slate-700/70 bg-obsidian-850 px-3 py-1.5">
          <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400">Collisions</span>
          <span
            className={`font-mono text-sm font-bold ${
              analytics.collision_count === 0 ? 'text-emerald-400' : 'text-red-400'
            }`}
          >
            {analytics.collision_count}
          </span>
        </div>
        <div className="hidden items-center gap-2 rounded-lg border border-slate-700/70 bg-obsidian-850 px-3 py-1.5 xl:flex">
          <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400">Status</span>
          <span className="font-mono text-xs font-semibold text-cyan-300">{status}</span>
        </div>
      </div>

      {/* Simulation Controls */}
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={onLaunchDemo}
          disabled={busy}
          className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/15 px-3 py-1.5 text-xs font-semibold text-amber-200 transition hover:bg-amber-500/25 disabled:opacity-50"
          title="Run repeatable Night Shift at Aisle 9 scenario"
        >
          <Sparkles className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Run Aisle 9 Demo</span>
        </button>

        {isRunning ? (
          <button
            type="button"
            onClick={onPause}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500/20 px-3 py-1.5 text-xs font-semibold text-amber-200 ring-1 ring-amber-400/40 hover:bg-amber-500/30 disabled:opacity-50"
          >
            <Pause className="h-3.5 w-3.5" />
            Pause
          </button>
        ) : (
          <button
            type="button"
            onClick={onStart}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/20 px-3 py-1.5 text-xs font-semibold text-emerald-200 ring-1 ring-emerald-400/40 hover:bg-emerald-500/30 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            Play
          </button>
        )}

        <button
          type="button"
          onClick={onStep}
          disabled={busy}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-obsidian-800 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700/70 disabled:opacity-50"
          title="Advance 1 deterministic simulation step"
        >
          <StepForward className="h-3.5 w-3.5" />
          Step
        </button>

        <button
          type="button"
          onClick={onReset}
          disabled={busy}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-obsidian-800 px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-700/70 disabled:opacity-50"
          title="Reset simulation"
        >
          <RotateCcw className="h-3.5 w-3.5" />
        </button>

        {/* Speed slider */}
        <div className="hidden items-center gap-2 rounded-lg border border-slate-800 bg-obsidian-850 px-2.5 py-1 lg:flex">
          <span className="text-[10px] text-slate-400">Speed</span>
          <input
            type="range"
            min={150}
            max={1200}
            step={50}
            value={1350 - tick_ms}
            onChange={(e) => onSpeedChange(1350 - Number(e.target.value))}
            className="h-1 w-16 cursor-pointer accent-cyan-400"
            title={`Tick interval: ${tick_ms}ms`}
          />
        </div>

        {/* Live WebSocket status badge */}
        <div
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider ${connColor}`}
        >
          {wsStatus === 'connected' ? (
            <Radio className="h-3 w-3 animate-pulse" />
          ) : wsStatus === 'disconnected' ? (
            <WifiOff className="h-3 w-3" />
          ) : (
            <CheckCircle2 className="h-3 w-3" />
          )}
          {wsStatus === 'connected' ? 'Live WS' : wsStatus}
        </div>
      </div>
    </header>
  );
};
