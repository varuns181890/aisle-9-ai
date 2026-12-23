import React from 'react';
import {
  Camera,
  Crosshair,
  Eye,
  Keyboard,
  Move,
  Send,
  ShieldPlus,
  User,
} from 'lucide-react';
import type {
  CameraMode,
  ObstacleType,
  WarehouseStateSnapshot,
} from '../../types/warehouse';
import { STATE_COLORS } from '../Three/coords';

interface Props {
  snapshot: WarehouseStateSnapshot;
  cameraMode: CameraMode;
  onCameraModeChange: (mode: CameraMode) => void;
  selectedRobotId: string | null;
  onSelectRobot: (id: string) => void;
  placeMode: boolean;
  onTogglePlaceMode: () => void;
  placeObstacleType: ObstacleType;
  onObstacleTypeChange: (t: ObstacleType) => void;
  quickCommand: string;
  onQuickCommandChange: (v: string) => void;
  onQuickCommandSubmit: (e: React.FormEvent) => void;
  nearbyRobotId: string | null;
}

const CAMERA_MODES: Array<{
  id: CameraMode;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: 'overhead', label: 'Overhead', icon: Eye },
  { id: 'manager', label: 'Manager 3P', icon: User },
  { id: 'free', label: 'Free Cam', icon: Move },
  { id: 'follow', label: 'Follow Bot', icon: Crosshair },
];

export const LiveWarehouseHud: React.FC<Props> = ({
  snapshot,
  cameraMode,
  onCameraModeChange,
  selectedRobotId,
  onSelectRobot,
  placeMode,
  onTogglePlaceMode,
  placeObstacleType,
  onObstacleTypeChange,
  quickCommand,
  onQuickCommandChange,
  onQuickCommandSubmit,
  nearbyRobotId,
}) => {
  const { analytics, robots, demo_phase } = snapshot;

  return (
    <>
      {/* Top-Left Camera Switcher + Demo Phase Pill */}
      <div className="pointer-events-none absolute left-4 top-4 z-20 flex flex-col gap-2">
        <div className="glass-hud pointer-events-auto inline-flex items-center gap-1 rounded-xl p-1">
          <Camera className="mx-1.5 h-3.5 w-3.5 text-cyan-400" />
          {CAMERA_MODES.map((m) => {
            const Icon = m.icon;
            const active = cameraMode === m.id;
            return (
              <button
                key={m.id}
                type="button"
                onClick={() => onCameraModeChange(m.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition ${
                  active
                    ? 'bg-cyan-500/25 text-cyan-100 ring-1 ring-cyan-400/50'
                    : 'text-slate-300 hover:bg-slate-800/70'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {m.label}
              </button>
            );
          })}
        </div>

        {/* Place dynamic obstacle right inside 3D scene */}
        <div className="glass-hud pointer-events-auto inline-flex w-fit items-center gap-2 rounded-xl px-2.5 py-1.5">
          <button
            type="button"
            onClick={onTogglePlaceMode}
            className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
              placeMode
                ? 'bg-red-500/25 text-red-200 ring-1 ring-red-400/60'
                : 'bg-slate-800/80 text-slate-200 hover:bg-slate-700'
            }`}
          >
            <ShieldPlus className="h-3.5 w-3.5" />
            {placeMode ? 'Click Floor to Drop Obstacle' : 'Drop Obstacle Mode'}
          </button>
          <select
            value={placeObstacleType}
            onChange={(e) => onObstacleTypeChange(e.target.value as ObstacleType)}
            className="rounded border border-slate-700 bg-obsidian-900 px-2 py-1 text-[11px] text-slate-200 focus:border-cyan-500 focus:outline-none"
          >
            <option value="PALLET">Pallet</option>
            <option value="BARRIER">Barrier</option>
            <option value="CONES">Cones</option>
            <option value="SPILL">Spill</option>
          </select>
        </div>

        {demo_phase && (
          <div className="glass-hud pointer-events-auto max-w-md rounded-lg px-3 py-1.5 font-mono text-[11px] text-amber-200">
            {demo_phase}
          </div>
        )}
      </div>

      {/* Top-Right Compact Telemetry Cards */}
      <div className="pointer-events-none absolute right-4 top-4 z-20 flex flex-col items-end gap-2">
        <div className="glass-hud pointer-events-auto grid grid-cols-2 gap-2 rounded-xl p-2.5 sm:grid-cols-4">
          <div className="px-2">
            <div className="text-[9px] uppercase tracking-wider text-slate-400">Active</div>
            <div className="font-mono text-sm font-bold text-cyan-300">
              {analytics.active_robots}/{analytics.total_robots}
            </div>
          </div>
          <div className="px-2">
            <div className="text-[9px] uppercase tracking-wider text-slate-400">Reroutes</div>
            <div className="font-mono text-sm font-bold text-violet-300">
              {analytics.reroute_count}
            </div>
          </div>
          <div className="px-2">
            <div className="text-[9px] uppercase tracking-wider text-slate-400">Deadlocks Fixed</div>
            <div className="font-mono text-sm font-bold text-amber-300">
              {analytics.deadlock_resolved_count}
            </div>
          </div>
          <div className="px-2">
            <div className="text-[9px] uppercase tracking-wider text-slate-400">Efficiency</div>
            <div className="font-mono text-sm font-bold text-emerald-300">
              {analytics.route_efficiency_pct}%
            </div>
          </div>
        </div>

        {/* Robot quick-select pills */}
        <div className="glass-hud pointer-events-auto flex flex-col gap-1.5 rounded-xl p-2">
          {robots.map((r) => {
            const color = STATE_COLORS[r.state] || r.accent_color;
            const isSel = selectedRobotId === r.id;
            const isNear = nearbyRobotId === r.id;
            return (
              <button
                key={r.id}
                type="button"
                onClick={() => onSelectRobot(r.id)}
                className={`flex w-52 items-center justify-between rounded-lg border px-2.5 py-1.5 text-left transition ${
                  isSel
                    ? 'border-cyan-400/70 bg-cyan-500/15'
                    : 'border-slate-700/60 bg-obsidian-900/65 hover:border-slate-600'
                }`}
              >
                <div>
                  <div className="flex items-center gap-1.5">
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ backgroundColor: r.accent_color }}
                    />
                    <span className="font-mono text-[11px] font-bold text-white">{r.id}</span>
                    {isNear && (
                      <span className="rounded bg-lime-500/20 px-1 text-[8px] font-semibold text-lime-200">
                        NEAR
                      </span>
                    )}
                  </div>
                  <div className="truncate font-mono text-[9px] text-slate-400">
                    ({r.row},{r.col}) · {r.total_steps} steps
                  </div>
                </div>
                <span
                  className="rounded px-1.5 py-0.5 font-mono text-[9px] font-semibold"
                  style={{
                    color,
                    backgroundColor: `${color}22`,
                  }}
                >
                  {r.state.replace(/_/g, ' ')}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Bottom Natural-Language Quick Command Bar + Manager Control Hint */}
      <div className="pointer-events-none absolute bottom-4 left-4 right-4 z-20 flex flex-col items-center gap-2 sm:flex-row sm:justify-between">
        <div className="glass-hud pointer-events-auto hidden items-center gap-2 rounded-lg px-3 py-1.5 text-[10px] text-slate-300 md:flex">
          <Keyboard className="h-3.5 w-3.5 text-lime-300" />
          <span>
            <strong className="text-lime-200">WASD / Arrows</strong> Move Manager ·{' '}
            <strong className="text-lime-200">Shift</strong> Sprint · Drag to Orbit
          </span>
        </div>

        <form
          onSubmit={onQuickCommandSubmit}
          className="glass-hud pointer-events-auto flex w-full max-w-xl items-center gap-2 rounded-xl px-3 py-2"
        >
          <input
            type="text"
            value={quickCommand}
            onChange={(e) => onQuickCommandChange(e.target.value)}
            placeholder='Try: "Add a pallet at row 6, column 7." or "Send Robot 2 to row 5, column 8."'
            className="flex-1 bg-transparent font-mono text-xs text-white placeholder-slate-400 focus:outline-none"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded-lg bg-cyan-500/25 px-3 py-1.5 text-xs font-semibold text-cyan-100 ring-1 ring-cyan-400/50 transition hover:bg-cyan-500/35"
          >
            <Send className="h-3.5 w-3.5" />
            Dispatch
          </button>
        </form>
      </div>
    </>
  );
};
