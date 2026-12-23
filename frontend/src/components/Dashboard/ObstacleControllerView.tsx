import React, { useState } from 'react';
import { ShieldAlert, Trash2, Zap } from 'lucide-react';
import type { ObstacleType, WarehouseStateSnapshot } from '../../types/warehouse';

interface Props {
  snapshot: WarehouseStateSnapshot;
  onAddObstacle: (row: number, col: number, type: ObstacleType) => Promise<void>;
  onRemoveObstacle: (row: number, col: number) => Promise<void>;
  onClearAll: () => Promise<void>;
}

export const ObstacleControllerView: React.FC<Props> = ({
  snapshot,
  onAddObstacle,
  onRemoveObstacle,
  onClearAll,
}) => {
  const [obsType, setObsType] = useState<ObstacleType>('PALLET');
  const dynamicObstacles = snapshot.obstacles.filter((o) => o.dynamic);

  const obstacleAt = (r: number, c: number) =>
    snapshot.obstacles.find((o) => o.row === r && o.col === c);
  const robotAt = (r: number, c: number) => snapshot.robots.find((rb) => rb.row === r && rb.col === c);
  const stationAt = (r: number, c: number) =>
    snapshot.stations.find((s) => s.row === r && s.col === c);

  const handleCellClick = async (r: number, c: number) => {
    const obs = obstacleAt(r, c);
    if (obs) {
      if (obs.dynamic) await onRemoveObstacle(r, c);
      return;
    }
    if (robotAt(r, c) || stationAt(r, c)) return;
    await onAddObstacle(r, c, obsType);
  };

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white">Dynamic Obstacle Controller</h2>
          <p className="mt-1 text-xs text-slate-400">
            Click any open cell on the tactical map to drop an obstacle and watch affected robots reroute live. Click red cells to clear.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={obsType}
            onChange={(e) => setObsType(e.target.value as ObstacleType)}
            className="rounded-lg border border-slate-700 bg-obsidian-950 px-3 py-1.5 text-xs text-white"
          >
            <option value="PALLET">Pallet</option>
            <option value="BARRIER">Barrier</option>
            <option value="CONES">Safety Cones</option>
            <option value="SPILL">Spill</option>
          </select>
          <button
            type="button"
            onClick={() => onAddObstacle(6, 7, 'PALLET')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/40 bg-amber-500/15 px-3 py-1.5 text-xs font-semibold text-amber-200 hover:bg-amber-500/25"
          >
            <Zap className="h-3.5 w-3.5" /> Block Aisle 9 (6,7)
          </button>
          <button
            type="button"
            onClick={onClearAll}
            disabled={dynamicObstacles.length === 0}
            className="inline-flex items-center gap-1.5 rounded-lg border border-red-500/35 bg-red-500/10 px-3 py-1.5 text-xs font-semibold text-red-200 hover:bg-red-500/20 disabled:opacity-40"
          >
            <Trash2 className="h-3.5 w-3.5" /> Clear Dynamic ({dynamicObstacles.length})
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        {/* Tactical 2D grid map */}
        <div className="industrial-panel overflow-x-auto rounded-xl p-4 xl:col-span-2">
          <div className="mb-3 flex flex-wrap items-center gap-4 text-[10px] text-slate-400">
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-sm bg-slate-700" /> Rack / Pillar
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-sm bg-red-500/80" /> Dynamic Obstacle
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-sm bg-emerald-500/50" /> Station
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-sm bg-cyan-400" /> Robot
            </span>
          </div>

          <div
            className="grid gap-1"
            style={{ gridTemplateColumns: `24px repeat(${snapshot.cols}, minmax(26px, 1fr))` }}
          >
            <div />
            {Array.from({ length: snapshot.cols }).map((_, c) => (
              <div key={c} className="text-center font-mono text-[9px] text-slate-500">
                {c}
              </div>
            ))}
            {Array.from({ length: snapshot.rows }).map((_, r) => (
              <React.Fragment key={r}>
                <div className="flex items-center justify-end pr-1 font-mono text-[9px] text-slate-500">
                  {r}
                </div>
                {Array.from({ length: snapshot.cols }).map((__, c) => {
                  const obs = obstacleAt(r, c);
                  const rb = robotAt(r, c);
                  const st = stationAt(r, c);
                  const isAisle9 = r >= 5 && r <= 8 && c === 7;
                  let cls = 'bg-obsidian-950/90 hover:bg-slate-800 border-slate-800';
                  let label = '';
                  if (obs && !obs.dynamic) {
                    cls = 'bg-slate-700/80 border-slate-600 cursor-not-allowed';
                    label = obs.obstacle_type === 'PILLAR' ? 'P' : 'R';
                  } else if (obs && obs.dynamic) {
                    cls = 'bg-red-500/75 border-red-300 text-white cursor-pointer hover:bg-red-500';
                    label = '✕';
                  } else if (rb) {
                    cls = 'border-white/70 text-slate-950 font-bold cursor-not-allowed';
                    label = rb.id;
                  } else if (st) {
                    cls = 'bg-emerald-500/25 border-emerald-400/60 text-emerald-200 cursor-not-allowed';
                    label = st.short_code;
                  } else if (isAisle9) {
                    cls = 'bg-amber-500/15 border-amber-500/40 hover:bg-amber-500/30 cursor-pointer';
                  }

                  return (
                    <button
                      key={`${r}-${c}`}
                      type="button"
                      onClick={() => handleCellClick(r, c)}
                      title={`(${r}, ${c})${obs ? ` - ${obs.label}` : ''}${rb ? ` - ${rb.id}` : ''}${st ? ` - ${st.name}` : ''}`}
                      className={`flex aspect-square items-center justify-center rounded border font-mono text-[9px] transition ${cls}`}
                      style={rb ? { backgroundColor: rb.accent_color } : undefined}
                    >
                      {label}
                    </button>
                  );
                })}
              </React.Fragment>
            ))}
          </div>
        </div>

        {/* Active dynamic obstacle list */}
        <div className="industrial-panel rounded-xl p-4">
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-red-300">
            <ShieldAlert className="h-4 w-4" /> Active Dynamic Obstacles ({dynamicObstacles.length})
          </div>
          {dynamicObstacles.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-500">
              All aisles are currently clear of dynamic obstructions.
            </p>
          ) : (
            <div className="space-y-2">
              {dynamicObstacles.map((o) => (
                <div
                  key={o.id}
                  className="flex items-center justify-between rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs"
                >
                  <div>
                    <div className="font-mono font-semibold text-red-200">
                      {o.obstacle_type} · ({o.row}, {o.col})
                    </div>
                    <div className="text-[10px] text-slate-400">{o.label}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onRemoveObstacle(o.row, o.col)}
                    className="rounded border border-slate-700 bg-obsidian-900 px-2 py-1 text-[10px] text-slate-200 hover:bg-slate-800"
                  >
                    Clear
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
