import React, { useEffect, useState } from 'react';
import { History, RefreshCw } from 'lucide-react';
import type { ReplayFrame, SimulationEvent } from '../../types/warehouse';
import { api } from '../../services/api';

interface Props {
  events: SimulationEvent[];
}

const SEV_COLOR: Record<string, string> = {
  INFO: 'border-slate-700 bg-obsidian-900/70 text-slate-300',
  SUCCESS: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-200',
  WARNING: 'border-amber-500/35 bg-amber-500/10 text-amber-200',
  ERROR: 'border-red-500/40 bg-red-500/12 text-red-200',
};

export const EventTimelineView: React.FC<Props> = ({ events }) => {
  const [robotFilter, setRobotFilter] = useState<string>('ALL');
  const [typeFilter, setTypeFilter] = useState<string>('ALL');
  const [replayFrames, setReplayFrames] = useState<ReplayFrame[]>([]);
  const [frameIdx, setFrameIdx] = useState<number>(0);

  const loadReplay = async () => {
    try {
      const frames = await api.getReplay();
      setReplayFrames(frames);
      setFrameIdx(Math.max(0, frames.length - 1));
    } catch {
      // keep existing
    }
  };

  useEffect(() => {
    loadReplay();
  }, []);

  const eventTypes = Array.from(new Set(events.map((e) => e.event_type))).sort();
  const filtered = events.filter((e) => {
    if (robotFilter !== 'ALL' && e.robot_id !== robotFilter) return false;
    if (typeFilter !== 'ALL' && e.event_type !== typeFilter) return false;
    return true;
  });

  const activeFrame = replayFrames[frameIdx];

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white">Event Timeline &amp; Replay</h2>
          <p className="mt-1 text-xs text-slate-400">
            Live WebSocket event stream and recorded step-by-step replay frames from the simulation engine.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <select
            value={robotFilter}
            onChange={(e) => setRobotFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-obsidian-950 px-2.5 py-1.5 text-xs text-white"
          >
            <option value="ALL">All Robots</option>
            <option value="R1">R1</option>
            <option value="R2">R2</option>
            <option value="R3">R3</option>
            <option value="R4">R4</option>
          </select>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-obsidian-950 px-2.5 py-1.5 text-xs text-white"
          >
            <option value="ALL">All Event Types</option>
            {eventTypes.map((et) => (
              <option key={et} value={et}>
                {et}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={loadReplay}
            className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/25"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh Replay
          </button>
        </div>
      </div>

      {/* Simulation Replay Scrubber */}
      {replayFrames.length > 0 && (
        <div className="industrial-panel mb-5 rounded-xl p-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="flex items-center gap-2 text-xs font-semibold text-cyan-300">
              <History className="h-4 w-4" /> Recorded Replay Scrubber
            </span>
            <span className="font-mono text-xs text-slate-300">
              Frame {frameIdx + 1}/{replayFrames.length} · Step {activeFrame?.step ?? 0} · Delivered:{' '}
              {activeFrame?.completed_deliveries ?? 0}
            </span>
          </div>
          <input
            type="range"
            min={0}
            max={Math.max(0, replayFrames.length - 1)}
            value={frameIdx}
            onChange={(e) => setFrameIdx(Number(e.target.value))}
            className="w-full cursor-pointer accent-cyan-400"
          />
          {activeFrame && (
            <div className="mt-3 flex flex-wrap gap-2">
              {activeFrame.robots.map((r) => (
                <div
                  key={r.id}
                  className="rounded-lg border border-slate-700 bg-obsidian-950/70 px-2.5 py-1.5 font-mono text-[10px] text-slate-200"
                >
                  <strong className="text-cyan-300">{r.id}</strong> ({r.row},{r.col}) · {r.state} ·{' '}
                  {r.total_steps}s
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Chronological Event Feed */}
      <div className="space-y-2">
        {filtered.length === 0 ? (
          <div className="industrial-panel rounded-xl p-8 text-center text-xs text-slate-500">
            No matching events recorded yet.
          </div>
        ) : (
          filtered.map((evt) => (
            <div
              key={evt.id}
              className={`flex flex-wrap items-start justify-between gap-2 rounded-lg border px-3.5 py-2.5 text-xs ${
                SEV_COLOR[evt.severity] || SEV_COLOR.INFO
              }`}
            >
              <div className="flex flex-col gap-0.5">
                <div className="flex flex-wrap items-center gap-2 font-mono text-[10px]">
                  <span className="rounded bg-slate-900/80 px-1.5 py-0.5 text-slate-300">
                    STEP {evt.step}
                  </span>
                  <span className="font-bold">{evt.event_type}</span>
                  {evt.robot_id && (
                    <span className="rounded bg-cyan-500/20 px-1.5 py-0.5 text-cyan-200">
                      {evt.robot_id}
                    </span>
                  )}
                  {evt.parcel_id && (
                    <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-amber-200">
                      {evt.parcel_id}
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-100">{evt.message}</p>
              </div>
              <span className="font-mono text-[10px] opacity-70">
                {new Date(evt.timestamp).toLocaleTimeString()}
              </span>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
