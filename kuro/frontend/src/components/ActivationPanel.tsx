import { Flame, Hand, RotateCcw } from "lucide-react";
import type { SystemStatus } from "../types/kuro";

interface ActivationPanelProps {
  status: SystemStatus | null;
  onTrigger: () => void;
  onReset: () => void;
  onToggleGesture: (enabled: boolean) => void;
  busy: boolean;
}

const ACTIVE_OR_DONE = new Set([
  "BACKGROUND_CAPTURE",
  "TRANSFORMATION_STARTED",
  "CROW_DISINTEGRATION",
  "FLOCK_DEPARTURE",
  "COMPLETED",
  "RESETTING",
]);

export function ActivationPanel({
  status,
  onTrigger,
  onReset,
  onToggleGesture,
  busy,
}: ActivationPanelProps) {
  const state = status?.state ?? "INITIALIZING";
  const isEffectActive = ACTIVE_OR_DONE.has(state);
  const gestureEnabled = status?.gesture.enabled ?? true;
  const confidence = status?.gesture.confidence ?? 0;
  const detected = status?.gesture.detected ?? false;

  return (
    <section className="rounded-xl border border-zinc-800/90 bg-[#0b0e15] p-4 shadow-lg">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Hand className="h-4 w-4 text-red-500" />
          <h2 className="text-xs font-semibold tracking-wider text-zinc-200 uppercase">
            Ram Seal Activation
          </h2>
        </div>
        <button
          type="button"
          onClick={() => onToggleGesture(!gestureEnabled)}
          className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition ${
            gestureEnabled
              ? "border-red-900/70 bg-red-950/40 text-red-300 hover:bg-red-950/70"
              : "border-zinc-700 bg-zinc-900 text-zinc-400 hover:text-zinc-200"
          }`}
        >
          {gestureEnabled ? "Gesture: ON" : "Gesture: OFF"}
        </button>
      </div>

      {/* Gesture Status & Confidence */}
      <div className="mb-3 rounded-lg border border-zinc-800/80 bg-[#07090e] p-3">
        <div className="mb-1.5 flex items-center justify-between text-xs">
          <span className="text-zinc-400">Seal Status</span>
          <span
            className={`font-medium ${
              detected ? "text-red-400" : "text-zinc-300"
            }`}
          >
            {detected ? "Ram Seal Detected" : status?.gesture.reason ?? "Waiting"}
          </span>
        </div>
        <div className="mb-1 flex items-center justify-between text-[11px] text-zinc-500">
          <span>Confidence ({status?.gesture.hands_visible ?? 0}/2 hands)</span>
          <span className="font-mono text-zinc-300">{Math.round(confidence * 100)}%</span>
        </div>
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-800">
          <div
            className={`h-full transition-all duration-100 ${
              detected ? "bg-red-500" : "bg-slate-500"
            }`}
            style={{ width: `${Math.round(confidence * 100)}%` }}
          />
        </div>
      </div>

      <p className="mb-4 text-xs leading-relaxed text-zinc-400">
        Raise the index and middle fingers of one hand vertically, then wrap your other
        hand around them. Hold steady for 1 second to trigger.
      </p>

      <div className="grid grid-cols-2 gap-2.5">
        <button
          type="button"
          disabled={busy || isEffectActive || state === "ERROR"}
          onClick={onTrigger}
          className="flex items-center justify-center gap-2 rounded-lg bg-red-700 px-3 py-2.5 text-xs font-semibold text-white transition hover:bg-red-600 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-500"
        >
          <Flame className="h-3.5 w-3.5" />
          Activate Effect
        </button>

        <button
          type="button"
          disabled={busy}
          onClick={onReset}
          className="flex items-center justify-center gap-2 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2.5 text-xs font-semibold text-zinc-200 transition hover:border-zinc-600 hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset Feed
        </button>
      </div>
    </section>
  );
}
