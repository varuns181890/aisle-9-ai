import React from 'react';
import {
  Activity,
  BarChart3,
  Bot,
  Box,
  ClipboardList,
  SquareTerminal,
  Settings,
  ShieldAlert,
  Warehouse,
} from 'lucide-react';
import type { NavSection } from '../../types/warehouse';

interface Props {
  active: NavSection;
  onChange: (section: NavSection) => void;
  blockedCount: number;
  activeRobots: number;
  totalRobots: number;
}

const NAV_ITEMS: Array<{
  id: NavSection;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: 'live', label: 'Live Warehouse', icon: Warehouse },
  { id: 'fleet', label: 'Robot Fleet', icon: Bot },
  { id: 'tasks', label: 'Task Manager', icon: ClipboardList },
  { id: 'commands', label: 'Command Centre', icon: SquareTerminal },
  { id: 'obstacles', label: 'Obstacle Controller', icon: ShieldAlert },
  { id: 'analytics', label: 'Simulation Analytics', icon: BarChart3 },
  { id: 'events', label: 'Event Timeline', icon: Activity },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export const Sidebar: React.FC<Props> = ({
  active,
  onChange,
  blockedCount,
  activeRobots,
  totalRobots,
}) => {
  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-slate-800/80 bg-obsidian-900/95">
      {/* Brand header */}
      <div className="flex items-center gap-3 border-b border-slate-800/80 px-4 py-4">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-cyan-500/40 bg-cyan-500/15 text-cyan-300 shadow-[0_0_20px_rgba(6,182,212,0.2)]">
          <Box className="h-5 w-5" />
        </div>
        <div>
          <div className="font-mono text-sm font-bold tracking-wider text-white">AISLE 9 AI</div>
          <div className="text-[10px] font-medium uppercase tracking-widest text-slate-400">
            Digital Twin v1.0
          </div>
        </div>
      </div>

      {/* Navigation items */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-2.5 py-3">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = active === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onChange(item.id)}
              className={`group flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left text-xs font-medium transition-all ${
                isActive
                  ? 'border border-cyan-500/35 bg-cyan-500/12 text-cyan-100 shadow-inner'
                  : 'border border-transparent text-slate-400 hover:bg-slate-800/55 hover:text-slate-100'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Icon
                  className={`h-4 w-4 ${
                    isActive ? 'text-cyan-400' : 'text-slate-500 group-hover:text-slate-300'
                  }`}
                />
                {item.label}
              </span>
              {item.id === 'fleet' && (
                <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-cyan-300">
                  {activeRobots}/{totalRobots}
                </span>
              )}
              {item.id === 'obstacles' && blockedCount > 0 && (
                <span className="rounded bg-red-500/20 px-1.5 py-0.5 font-mono text-[10px] text-red-300">
                  {blockedCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Safety Invariant Status Footer */}
      <div className="border-t border-slate-800/80 p-3">
        <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-3 py-2">
          <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-emerald-300">
            <span>Safety Lock</span>
            <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />
          </div>
          <p className="mt-0.5 text-[10px] text-emerald-100/75">
            Space-Time A* + Swap Prevention Active
          </p>
        </div>
      </div>
    </aside>
  );
};
