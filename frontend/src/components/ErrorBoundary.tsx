import React from 'react';
import { AlertTriangle, RotateCcw } from 'lucide-react';

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode; fallbackTitle?: string }, State> {
  constructor(props: { children: React.ReactNode; fallbackTitle?: string }) {
    super(props);
    this.state = { hasError: false, message: '' };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error?.message || 'Unexpected rendering error.' };
  }

  override componentDidCatch(error: Error): void {
    // Keep console diagnostic for developers without crashing whole app
    console.error('[AISLE 9 AI ErrorBoundary]', error);
  }

  override render(): React.ReactNode {
    if (this.state.hasError) {
      return (
        <div className="flex h-full w-full flex-col items-center justify-center rounded-xl border border-red-500/30 bg-obsidian-900/95 p-6 text-center">
          <AlertTriangle className="mb-3 h-10 w-10 text-red-400" />
          <h3 className="text-base font-semibold text-white">
            {this.props.fallbackTitle || 'Module recovered from a display error'}
          </h3>
          <p className="mt-1 max-w-md text-xs text-slate-400">{this.state.message}</p>
          <button
            type="button"
            onClick={() => this.setState({ hasError: false, message: '' })}
            className="mt-4 inline-flex items-center gap-2 rounded-lg bg-signal-cyan/20 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-signal-cyan/30"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Retry View
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
