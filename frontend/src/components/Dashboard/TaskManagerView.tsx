import React, { useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import type { TaskPriority, WarehouseStateSnapshot } from '../../types/warehouse';

interface Props {
  snapshot: WarehouseStateSnapshot;
  onCreateTask: (payload: {
    kind: 'PICKUP_DELIVER' | 'MOVE';
    robot_id: string | null;
    parcel_id: string | null;
    pickup_row: number | null;
    pickup_col: number | null;
    destination_row: number;
    destination_col: number;
    destination_label: string;
    priority: TaskPriority;
  }) => Promise<void>;
  onCancelTask: (taskId: string) => Promise<void>;
}

const STATUS_BADGE: Record<string, string> = {
  PENDING: 'bg-slate-700/60 text-slate-200 border-slate-600',
  ASSIGNED: 'bg-cyan-500/15 text-cyan-200 border-cyan-500/40',
  IN_PROGRESS: 'bg-blue-500/15 text-blue-200 border-blue-500/40',
  COMPLETED: 'bg-emerald-500/15 text-emerald-200 border-emerald-500/40',
  BLOCKED: 'bg-red-500/15 text-red-200 border-red-500/40',
  CANCELLED: 'bg-slate-800 text-slate-400 border-slate-700',
  FAILED: 'bg-red-900/40 text-red-300 border-red-500/50',
};

export const TaskManagerView: React.FC<Props> = ({ snapshot, onCreateTask, onCancelTask }) => {
  const [kind, setKind] = useState<'PICKUP_DELIVER' | 'MOVE'>('PICKUP_DELIVER');
  const [robotId, setRobotId] = useState<string>('');
  const [parcelId, setParcelId] = useState<string>('');
  const [pickupRow, setPickupRow] = useState(10);
  const [pickupCol, setPickupCol] = useState(4);
  const [stationId, setStationId] = useState('STATION_A');
  const [priority, setPriority] = useState<TaskPriority>('NORMAL');
  const [submitting, setSubmitting] = useState(false);

  const availableParcels = snapshot.parcels.filter((p) => p.state === 'AT_PICKUP');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const st = snapshot.stations.find((s) => s.id === stationId) || snapshot.stations[0];
      const chosenParcel = snapshot.parcels.find((p) => p.id === parcelId);
      await onCreateTask({
        kind,
        robot_id: robotId || null,
        parcel_id: kind === 'PICKUP_DELIVER' ? parcelId || null : null,
        pickup_row:
          kind === 'PICKUP_DELIVER' ? (chosenParcel ? chosenParcel.pickup_row : pickupRow) : null,
        pickup_col:
          kind === 'PICKUP_DELIVER' ? (chosenParcel ? chosenParcel.pickup_col : pickupCol) : null,
        destination_row: st.row,
        destination_col: st.col,
        destination_label: st.name,
        priority,
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="h-full overflow-y-auto p-6">
      <h2 className="text-xl font-bold text-white">Task Manager</h2>
      <p className="mt-1 text-xs text-slate-400">
        Dispatch validated pickup-and-delivery or repositioning jobs. Duplicate parcel custody is strictly blocked by the engine.
      </p>

      {/* Task Creation Form */}
      <form onSubmit={handleSubmit} className="industrial-panel mt-5 rounded-xl p-5">
        <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-cyan-300">
          <Plus className="h-4 w-4" /> Dispatch New Task
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div>
            <label className="mb-1 block text-[10px] uppercase text-slate-400">Task Type</label>
            <select
              value={kind}
              onChange={(e) => setKind(e.target.value as 'PICKUP_DELIVER' | 'MOVE')}
              className="w-full rounded-lg border border-slate-700 bg-obsidian-950 px-2.5 py-2 text-xs text-white"
            >
              <option value="PICKUP_DELIVER">Pickup &amp; Deliver</option>
              <option value="MOVE">Direct Move</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-[10px] uppercase text-slate-400">Robot</label>
            <select
              value={robotId}
              onChange={(e) => setRobotId(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-obsidian-950 px-2.5 py-2 text-xs text-white"
            >
              <option value="">Auto (Nearest Idle)</option>
              {snapshot.robots.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.id} — {r.state}
                </option>
              ))}
            </select>
          </div>
          {kind === 'PICKUP_DELIVER' && (
            <>
              <div>
                <label className="mb-1 block text-[10px] uppercase text-slate-400">Staged Parcel</label>
                <select
                  value={parcelId}
                  onChange={(e) => setParcelId(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-obsidian-950 px-2.5 py-2 text-xs text-white"
                >
                  <option value="">Custom Pickup Cell</option>
                  {availableParcels.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.id} ({p.pickup_row},{p.pickup_col})
                    </option>
                  ))}
                </select>
              </div>
              {!parcelId && (
                <div className="flex gap-2">
                  <div className="flex-1">
                    <label className="mb-1 block text-[10px] uppercase text-slate-400">Row</label>
                    <input
                      type="number"
                      min={0}
                      max={snapshot.rows - 1}
                      value={pickupRow}
                      onChange={(e) => setPickupRow(Number(e.target.value))}
                      className="w-full rounded-lg border border-slate-700 bg-obsidian-950 px-2 py-2 font-mono text-xs text-white"
                    />
                  </div>
                  <div className="flex-1">
                    <label className="mb-1 block text-[10px] uppercase text-slate-400">Col</label>
                    <input
                      type="number"
                      min={0}
                      max={snapshot.cols - 1}
                      value={pickupCol}
                      onChange={(e) => setPickupCol(Number(e.target.value))}
                      className="w-full rounded-lg border border-slate-700 bg-obsidian-950 px-2 py-2 font-mono text-xs text-white"
                    />
                  </div>
                </div>
              )}
            </>
          )}
          <div>
            <label className="mb-1 block text-[10px] uppercase text-slate-400">Destination</label>
            <select
              value={stationId}
              onChange={(e) => setStationId(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-obsidian-950 px-2.5 py-2 text-xs text-white"
            >
              {snapshot.stations.map((st) => (
                <option key={st.id} value={st.id}>
                  {st.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-[10px] uppercase text-slate-400">Priority</label>
            <select
              value={priority}
              onChange={(e) => setPriority(e.target.value as TaskPriority)}
              className="w-full rounded-lg border border-slate-700 bg-obsidian-950 px-2.5 py-2 text-xs text-white"
            >
              <option value="LOW">LOW</option>
              <option value="NORMAL">NORMAL</option>
              <option value="HIGH">HIGH</option>
              <option value="CRITICAL">CRITICAL</option>
            </select>
          </div>
        </div>
        <div className="mt-4 flex justify-end">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500/25 px-4 py-2 text-xs font-semibold text-cyan-100 ring-1 ring-cyan-400/50 hover:bg-cyan-500/35 disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" />
            {submitting ? 'Assigning…' : 'Assign Task'}
          </button>
        </div>
      </form>

      {/* Task Queue Table */}
      <div className="industrial-panel mt-5 overflow-hidden rounded-xl">
        <div className="border-b border-slate-800 px-5 py-3 text-xs font-semibold uppercase tracking-wider text-slate-300">
          Task History &amp; Active Queue ({snapshot.tasks.length})
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-obsidian-950/60 text-[10px] uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-2.5">Task</th>
                <th className="px-4 py-2.5">Robot</th>
                <th className="px-4 py-2.5">Parcel</th>
                <th className="px-4 py-2.5">Destination</th>
                <th className="px-4 py-2.5">Priority</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Steps / Wait</th>
                <th className="px-4 py-2.5">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {snapshot.tasks.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-500">
                    No tasks yet. Click &ldquo;Run Aisle 9 Demo&rdquo; or dispatch a task above.
                  </td>
                </tr>
              ) : (
                snapshot.tasks.map((task) => (
                  <tr key={task.id} className="hover:bg-slate-800/30">
                    <td className="px-4 py-2.5 font-mono font-semibold text-white">{task.id}</td>
                    <td className="px-4 py-2.5 font-mono text-cyan-300">{task.robot_id || 'Unassigned'}</td>
                    <td className="px-4 py-2.5 font-mono text-amber-300">{task.parcel_id || '—'}</td>
                    <td className="px-4 py-2.5 text-slate-200">
                      {task.destination_label}
                      <span className="ml-1 font-mono text-[10px] text-slate-500">
                        ({task.destination_row},{task.destination_col})
                      </span>
                      {task.blocked_reason && (
                        <div className="mt-0.5 text-[10px] text-red-300">{task.blocked_reason}</div>
                      )}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[10px] text-slate-300">{task.priority}</td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold ${
                          STATUS_BADGE[task.status] || 'bg-slate-800 text-slate-300'
                        }`}
                      >
                        {task.status}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-300">
                      {task.actual_steps}s / {task.wait_steps}w
                      {task.reroute_count > 0 && (
                        <span className="ml-1 text-violet-300">({task.reroute_count} rr)</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      {task.status !== 'COMPLETED' && task.status !== 'CANCELLED' && (
                        <button
                          type="button"
                          onClick={() => onCancelTask(task.id)}
                          className="inline-flex items-center gap-1 rounded border border-red-500/30 bg-red-500/10 px-2 py-1 text-[10px] text-red-200 hover:bg-red-500/20"
                        >
                          <Trash2 className="h-3 w-3" /> Cancel
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
