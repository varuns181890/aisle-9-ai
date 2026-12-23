import React, { useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Mic,
  MicOff,
  Play,
  Send,
  Sparkles,
} from 'lucide-react';
import type { ParsedCommand } from '../../types/warehouse';

interface Props {
  history: ParsedCommand[];
  onSendCommand: (text: string, execute: boolean) => Promise<ParsedCommand | null>;
}

const EXAMPLE_COMMANDS = [
  'Robot 1, pick the box from row 10, column 4 and deliver it to packing station A.',
  'Send Robot 2 to row 5, column 8.',
  'Add a pallet at row 6, column 7.',
  'Stop all robots.',
  'Resume warehouse operations.',
  'Change Robot 3 destination to station B.',
  'Find the shortest available route to Zone C.',
  'Remove pallet at row 6, column 7.',
];

export const CommandCentreView: React.FC<Props> = ({ history, onSendCommand }) => {
  const [input, setInput] = useState('');
  const [previewMode, setPreviewMode] = useState(false);
  const [pendingPreview, setPendingPreview] = useState<ParsedCommand | null>(null);
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || busy) return;
    setBusy(true);
    try {
      const res = await onSendCommand(input.trim(), !previewMode);
      if (previewMode && res && res.valid) {
        setPendingPreview(res);
      } else {
        setPendingPreview(null);
        if (res?.executed) setInput('');
      }
    } finally {
      setBusy(false);
    }
  };

  const confirmExecute = async () => {
    if (!pendingPreview) return;
    setBusy(true);
    try {
      await onSendCommand(pendingPreview.sanitized_text, true);
      setPendingPreview(null);
      setInput('');
    } finally {
      setBusy(false);
    }
  };

  const handleVoice = () => {
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown })
        .SpeechRecognition ||
      (window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown })
        .webkitSpeechRecognition;
    if (!SpeechRec) {
      alert('Voice input is not supported in this browser. Typed commands always work.');
      return;
    }
    const recognition = new (SpeechRec as new () => {
      lang: string;
      interimResults: boolean;
      onresult: (event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
      onend: () => void;
      onerror: () => void;
      start: () => void;
    })();
    recognition.lang = 'en-US';
    recognition.interimResults = false;
    setListening(true);
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript || '';
      if (transcript) setInput(transcript);
    };
    recognition.onend = () => setListening(false);
    recognition.onerror = () => setListening(false);
    recognition.start();
  };

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="mb-5">
        <h2 className="text-xl font-bold text-white">Natural-Language Command Centre</h2>
        <p className="mt-1 text-xs text-slate-400">
          Deterministic parser converts plain-English orders into strictly validated structured tasks — no LLM ever directly moves a robot.
        </p>
      </div>

      {/* Command input box */}
      <form onSubmit={handleSubmit} className="industrial-panel rounded-xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-cyan-300">
            <Sparkles className="h-4 w-4" /> Supervisor Order Console
          </div>
          <label className="flex cursor-pointer items-center gap-2 text-[11px] text-slate-300">
            <input
              type="checkbox"
              checked={previewMode}
              onChange={(e) => setPreviewMode(e.target.checked)}
              className="rounded border-slate-600 bg-obsidian-950 accent-cyan-400"
            />
            Require confirmation before execution
          </label>
        </div>

        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder='e.g. "Robot 1, pick the box from row 10, column 4 and deliver it to packing station A."'
            className="flex-1 rounded-xl border border-slate-700 bg-obsidian-950 px-4 py-3 font-mono text-sm text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
          />
          <button
            type="button"
            onClick={handleVoice}
            className={`inline-flex items-center justify-center rounded-xl border px-3.5 transition ${
              listening
                ? 'border-red-400 bg-red-500/20 text-red-200 animate-pulse'
                : 'border-slate-700 bg-obsidian-850 text-slate-300 hover:bg-slate-700'
            }`}
            title="Voice input (Web Speech API)"
          >
            {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          </button>
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="inline-flex items-center gap-2 rounded-xl bg-cyan-500/25 px-5 py-3 text-xs font-semibold text-cyan-100 ring-1 ring-cyan-400/50 transition hover:bg-cyan-500/35 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            {previewMode ? 'Parse & Preview' : 'Execute'}
          </button>
        </div>

        {/* Example quick chips */}
        <div className="mt-4 flex flex-wrap gap-2">
          {EXAMPLE_COMMANDS.map((cmd) => (
            <button
              key={cmd}
              type="button"
              onClick={() => setInput(cmd)}
              className="rounded-lg border border-slate-700/80 bg-obsidian-900/70 px-2.5 py-1 text-left font-mono text-[10px] text-slate-300 transition hover:border-cyan-500/50 hover:text-cyan-200"
            >
              {cmd}
            </button>
          ))}
        </div>
      </form>

      {/* Confirmation Preview Card */}
      {pendingPreview && (
        <div className="mt-4 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="font-mono text-xs font-bold text-amber-200">
                CONFIRM STRUCTURED INTENT · {pendingPreview.intent}
              </div>
              <p className="mt-1 text-xs text-slate-200">{pendingPreview.explanation}</p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setPendingPreview(null)}
                className="rounded-lg border border-slate-600 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={confirmExecute}
                disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/25 px-3 py-1.5 text-xs font-semibold text-emerald-100 ring-1 ring-emerald-400/50 hover:bg-emerald-500/35"
              >
                <Play className="h-3.5 w-3.5" /> Confirm &amp; Execute
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Command Execution Log */}
      <div className="mt-6 space-y-3">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Parsed Command History ({history.length})
        </h3>
        {history.length === 0 ? (
          <div className="industrial-panel rounded-xl p-8 text-center text-xs text-slate-500">
            No commands sent yet. Pick a sample chip above or type your own instruction.
          </div>
        ) : (
          history.map((item, idx) => (
            <div
              key={`${item.timestamp}-${idx}`}
              className={`rounded-xl border p-4 ${
                item.valid
                  ? 'border-emerald-500/30 bg-emerald-500/5'
                  : 'border-red-500/35 bg-red-500/10'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {item.valid ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  ) : (
                    <AlertCircle className="h-4 w-4 text-red-400" />
                  )}
                  <span className="font-mono text-xs font-bold text-white">{item.intent}</span>
                  {item.executed && (
                    <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-emerald-300">
                      EXECUTED
                    </span>
                  )}
                  {!item.executed && item.valid && (
                    <span className="rounded bg-amber-500/20 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-amber-200">
                      PREVIEW
                    </span>
                  )}
                  {item.route_distance !== null && (
                    <span className="rounded bg-cyan-500/15 px-1.5 py-0.5 font-mono text-[9px] text-cyan-200">
                      {item.route_distance} steps
                    </span>
                  )}
                </div>
                <span className="font-mono text-[10px] text-slate-500">
                  {new Date(item.timestamp).toLocaleTimeString()}
                </span>
              </div>
              <p className="mt-1.5 font-mono text-xs text-slate-300">&ldquo;{item.sanitized_text}&rdquo;</p>
              <p className="mt-1 text-xs text-slate-200">{item.explanation}</p>
              {item.errors.length > 0 && (
                <ul className="mt-2 space-y-0.5 text-xs text-red-300">
                  {item.errors.map((err, i) => (
                    <li key={i}>• {err}</li>
                  ))}
                </ul>
              )}
              {item.warnings.length > 0 && (
                <ul className="mt-1.5 space-y-0.5 text-[11px] text-amber-300">
                  {item.warnings.map((w, i) => (
                    <li key={i}>Note: {w}</li>
                  ))}
                </ul>
              )}
              {item.structured_task && (
                <pre className="mt-2 overflow-x-auto rounded-lg bg-obsidian-950/90 p-2.5 font-mono text-[10px] text-cyan-200">
                  {JSON.stringify(item.structured_task, null, 2)}
                </pre>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};
