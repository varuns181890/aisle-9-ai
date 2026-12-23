import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, Info, Loader2, WifiOff } from 'lucide-react';
import { api } from './services/api';
import { WarehouseWsClient, type WsConnectionStatus } from './services/ws';
import type {
  CameraMode,
  HealthResponse,
  NavSection,
  ObstacleType,
  ParsedCommand,
  SimulationEvent,
  TaskPriority,
  WarehouseStateSnapshot,
} from './types/warehouse';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Sidebar } from './components/Layout/Sidebar';
import { TopBar } from './components/Layout/TopBar';
import { WarehouseScene } from './components/Three/WarehouseScene';
import { LiveWarehouseHud } from './components/Dashboard/LiveWarehouseHud';
import { RobotFleetView } from './components/Dashboard/RobotFleetView';
import { TaskManagerView } from './components/Dashboard/TaskManagerView';
import { CommandCentreView } from './components/Dashboard/CommandCentreView';
import { ObstacleControllerView } from './components/Dashboard/ObstacleControllerView';
import { AnalyticsView } from './components/Dashboard/AnalyticsView';
import { EventTimelineView } from './components/Dashboard/EventTimelineView';
import { SettingsView } from './components/Dashboard/SettingsView';

interface Toast {
  id: number;
  kind: 'success' | 'error' | 'info';
  message: string;
}

export default function App() {
  const [section, setSection] = useState<NavSection>('live');
  const [snapshot, setSnapshot] = useState<WarehouseStateSnapshot | null>(null);
  const [events, setEvents] = useState<SimulationEvent[]>([]);
  const [commandHistory, setCommandHistory] = useState<ParsedCommand[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [wsStatus, setWsStatus] = useState<WsConnectionStatus>('connecting');
  const [backendError, setBackendError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // 3D Scene state
  const [cameraMode, setCameraMode] = useState<CameraMode>('overhead');
  const [selectedRobotId, setSelectedRobotId] = useState<string | null>('R1');
  const [nearbyRobotId, setNearbyRobotId] = useState<string | null>(null);
  const [placeMode, setPlaceMode] = useState(false);
  const [placeObstacleType, setPlaceObstacleType] = useState<ObstacleType>('PALLET');
  const [quickCommand, setQuickCommand] = useState('');

  // Toast notifications
  const [toasts, setToasts] = useState<Toast[]>([]);
  const toastSeq = useRef(0);

  const pushToast = useCallback((kind: Toast['kind'], message: string) => {
    const id = ++toastSeq.current;
    setToasts((prev) => [{ id, kind, message }, ...prev].slice(0, 4));
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const refreshBootstrap = useCallback(async () => {
    try {
      const [h, s, evts] = await Promise.all([api.health(), api.getState(), api.getEvents({ limit: 150 })]);
      setHealth(h);
      setSnapshot(s);
      setEvents(evts);
      setBackendError(null);
    } catch (err) {
      setBackendError(err instanceof Error ? err.message : 'Unable to reach simulation backend.');
    }
  }, []);

  useEffect(() => {
    refreshBootstrap();
    const client = new WarehouseWsClient({
      onState: (next) => {
        setSnapshot(next);
        setBackendError(null);
      },
      onEvent: (evt) => {
        setEvents((prev) => {
          if (prev.some((e) => e.id === evt.id)) return prev;
          return [evt, ...prev].slice(0, 250);
        });
      },
      onStatus: setWsStatus,
    });
    client.connect();
    const healthTimer = window.setInterval(() => {
      api.health().then(setHealth).catch(() => undefined);
    }, 15000);
    return () => {
      client.disconnect();
      window.clearInterval(healthTimer);
    };
  }, [refreshBootstrap]);

  const runAction = async (fn: () => Promise<WarehouseStateSnapshot>, okMsg?: string) => {
    setBusy(true);
    try {
      const next = await fn();
      setSnapshot(next);
      if (okMsg) pushToast('success', okMsg);
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Action failed.');
    } finally {
      setBusy(false);
    }
  };

  const handlePlaceObstacle = async (row: number, col: number, type: ObstacleType) => {
    try {
      const res = await api.addObstacle(row, col, type);
      setSnapshot(res.state);
      const msg =
        res.affected_robots.length > 0
          ? `Placed ${type} at (${row},${col}) — rerouted ${res.affected_robots.join(', ')}`
          : `Placed ${type} at (${row},${col})`;
      pushToast('info', msg);
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Cannot place obstacle there.');
    }
  };

  const handleRemoveObstacle = async (row: number, col: number) => {
    try {
      const res = await api.removeObstacle(row, col);
      setSnapshot(res.state);
      pushToast('success', `Cleared obstacle at (${row},${col})`);
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Cannot remove obstacle.');
    }
  };

  const handleClearObstacles = async () => {
    try {
      const res = await api.clearObstacles();
      setSnapshot(res.state);
      pushToast('success', `Cleared ${res.removed_count} dynamic obstacle(s).`);
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Failed to clear obstacles.');
    }
  };

  const handleSendCommand = async (text: string, execute = true): Promise<ParsedCommand | null> => {
    try {
      const res = await api.sendCommand(text, execute);
      setSnapshot(res.state);
      setCommandHistory((prev) => [res.command, ...prev].slice(0, 40));
      if (!res.command.valid) {
        pushToast('error', res.command.errors[0] || 'Command rejected.');
      } else if (res.command.executed) {
        pushToast('success', res.command.explanation);
      } else {
        pushToast('info', `Preview ready: ${res.command.intent}`);
      }
      return res.command;
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Command request failed.');
      return null;
    }
  };

  const handleCreateTask = async (payload: {
    kind: 'PICKUP_DELIVER' | 'MOVE';
    robot_id: string | null;
    parcel_id: string | null;
    pickup_row: number | null;
    pickup_col: number | null;
    destination_row: number;
    destination_col: number;
    destination_label: string;
    priority: TaskPriority;
  }) => {
    try {
      const res = await api.createTask(payload);
      setSnapshot(res.state);
      pushToast('success', 'Task dispatched safely.');
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Task dispatch failed.');
    }
  };

  const handleCancelTask = async (taskId: string) => {
    try {
      await api.cancelTask(taskId);
      const next = await api.getState();
      setSnapshot(next);
      pushToast('info', `Cancelled ${taskId}`);
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Could not cancel task.');
    }
  };

  const handleRedirect = async (robotId: string, row: number, col: number, label: string) => {
    try {
      await api.redirectRobot(robotId, row, col, label);
      const next = await api.getState();
      setSnapshot(next);
      pushToast('success', `Redirected ${robotId} → ${label}`);
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Redirect failed.');
    }
  };

  if (!snapshot) {
    return (
      <div className="flex h-screen w-screen flex-col items-center justify-center bg-obsidian-950 p-6 text-center text-slate-200">
        {backendError ? (
          <div className="industrial-panel max-w-md rounded-2xl p-6">
            <WifiOff className="mx-auto mb-3 h-10 w-10 text-red-400" />
            <h1 className="font-mono text-lg font-bold text-white">AISLE 9 AI Backend Unreachable</h1>
            <p className="mt-2 text-xs text-slate-400">{backendError}</p>
            <p className="mt-2 font-mono text-[10px] text-slate-500">
              Start FastAPI with: uvicorn app.main:app --port 8000
            </p>
            <button
              type="button"
              onClick={refreshBootstrap}
              className="mt-4 rounded-lg bg-cyan-500/25 px-4 py-2 text-xs font-semibold text-cyan-100 ring-1 ring-cyan-400/50 hover:bg-cyan-500/35"
            >
              Retry Connection
            </button>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-3">
            <Loader2 className="h-8 w-8 animate-spin text-cyan-400" />
            <p className="font-mono text-xs tracking-wider text-slate-400">
              CONNECTING TO AISLE 9 AI SIMULATION ENGINE…
            </p>
          </div>
        )}
      </div>
    );
  }

  return (
    <ErrorBoundary fallbackTitle="AISLE 9 AI Dashboard Recovery">
      <div className="flex h-screen w-screen overflow-hidden bg-obsidian-950 text-slate-100">
        <Sidebar
          active={section}
          onChange={setSection}
          blockedCount={snapshot.analytics.blocked_tasks}
          activeRobots={snapshot.analytics.active_robots}
          totalRobots={snapshot.analytics.total_robots}
        />

        <div className="flex min-w-0 flex-1 flex-col">
          <TopBar
            snapshot={snapshot}
            wsStatus={wsStatus}
            busy={busy}
            onStart={() => runAction(api.start, 'Simulation running.')}
            onPause={() => runAction(api.pause, 'Simulation paused.')}
            onStep={() => runAction(() => api.step(1))}
            onReset={() => runAction(api.reset, 'Warehouse reset.')}
            onLaunchDemo={() => runAction(api.launchDemo, 'Night Shift at Aisle 9 Demo launched!')}
            onSpeedChange={(ms) => runAction(() => api.setSpeed(ms))}
          />

          <main className="relative min-h-0 flex-1 overflow-hidden">
            {section === 'live' && (
              <div className="relative h-full w-full">
                <ErrorBoundary fallbackTitle="3D Warehouse Renderer Recovery">
                  <WarehouseScene
                    snapshot={snapshot}
                    cameraMode={cameraMode}
                    selectedRobotId={selectedRobotId}
                    onSelectRobot={(id) => {
                      setSelectedRobotId(id);
                      pushToast('info', `Selected ${id}`);
                    }}
                    placeMode={placeMode}
                    placeObstacleType={placeObstacleType}
                    onPlaceObstacle={handlePlaceObstacle}
                    onRemoveObstacle={handleRemoveObstacle}
                    onNearbyRobotChange={setNearbyRobotId}
                  />
                </ErrorBoundary>
                <LiveWarehouseHud
                  snapshot={snapshot}
                  cameraMode={cameraMode}
                  onCameraModeChange={setCameraMode}
                  selectedRobotId={selectedRobotId}
                  onSelectRobot={setSelectedRobotId}
                  placeMode={placeMode}
                  onTogglePlaceMode={() => setPlaceMode((v) => !v)}
                  placeObstacleType={placeObstacleType}
                  onObstacleTypeChange={setPlaceObstacleType}
                  quickCommand={quickCommand}
                  onQuickCommandChange={setQuickCommand}
                  onQuickCommandSubmit={async (e) => {
                    e.preventDefault();
                    if (!quickCommand.trim()) return;
                    const res = await handleSendCommand(quickCommand.trim(), true);
                    if (res?.executed) setQuickCommand('');
                  }}
                  nearbyRobotId={nearbyRobotId}
                />
              </div>
            )}

            {section === 'fleet' && (
              <RobotFleetView
                snapshot={snapshot}
                onFollowRobot={(id) => {
                  setSelectedRobotId(id);
                  setCameraMode('follow');
                  setSection('live');
                }}
                onRedirect={handleRedirect}
              />
            )}

            {section === 'tasks' && (
              <TaskManagerView
                snapshot={snapshot}
                onCreateTask={handleCreateTask}
                onCancelTask={handleCancelTask}
              />
            )}

            {section === 'commands' && (
              <CommandCentreView history={commandHistory} onSendCommand={handleSendCommand} />
            )}

            {section === 'obstacles' && (
              <ObstacleControllerView
                snapshot={snapshot}
                onAddObstacle={handlePlaceObstacle}
                onRemoveObstacle={handleRemoveObstacle}
                onClearAll={handleClearObstacles}
              />
            )}

            {section === 'analytics' && <AnalyticsView snapshot={snapshot} />}

            {section === 'events' && <EventTimelineView events={events} />}

            {section === 'settings' && (
              <SettingsView
                snapshot={snapshot}
                health={health}
                wsStatus={wsStatus}
                onSpeedChange={(ms) => runAction(() => api.setSpeed(ms))}
                onReset={() => runAction(api.reset, 'Warehouse reset.')}
                onLaunchDemo={() => runAction(api.launchDemo, 'Night Shift Demo started!')}
              />
            )}
          </main>
        </div>

        {/* Live Toast Stack */}
        <div className="pointer-events-none fixed bottom-20 right-4 z-50 flex flex-col gap-2">
          {toasts.map((t) => (
            <div
              key={t.id}
              className={`pointer-events-auto flex max-w-sm items-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs shadow-xl backdrop-blur-md ${
                t.kind === 'success'
                  ? 'border-emerald-500/40 bg-emerald-950/90 text-emerald-100'
                  : t.kind === 'error'
                  ? 'border-red-500/40 bg-red-950/90 text-red-100'
                  : 'border-cyan-500/35 bg-obsidian-900/92 text-cyan-100'
              }`}
            >
              {t.kind === 'success' ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
              ) : t.kind === 'error' ? (
                <AlertTriangle className="h-4 w-4 shrink-0 text-red-400" />
              ) : (
                <Info className="h-4 w-4 shrink-0 text-cyan-400" />
              )}
              <span>{t.message}</span>
            </div>
          ))}
        </div>
      </div>
    </ErrorBoundary>
  );
}
