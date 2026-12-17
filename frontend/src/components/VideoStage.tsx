import { Camera, Feather, Radio } from "lucide-react";
import type { SystemStatus } from "../types/kuro";

interface VideoStageProps {
  frameSrc: string | null;
  status: SystemStatus | null;
  wsConnected: boolean;
}

const STATE_LABELS: Record<string, string> = {
  INITIALIZING: "Initializing Pipeline",
  CAMERA_READY: "Standby — Manual Ready",
  DETECTING_GESTURE: "Awaiting Ram Seal",
  RAM_DETECTED: "Ram Seal Locked",
  BACKGROUND_CAPTURE: "Capturing Environment",
  TRANSFORMATION_STARTED: "Genjutsu Initiated",
  CROW_DISINTEGRATION: "Crow Disintegration",
  FLOCK_DEPARTURE: "Flock Departure",
  COMPLETED: "Disintegration Complete",
  RESETTING: "Restoring Feed",
  ERROR: "Pipeline Error",
};

export function VideoStage({ frameSrc, status, wsConnected }: VideoStageProps) {
  const state = status?.state ?? "INITIALIZING";

  return (
    <div className="relative overflow-hidden rounded-xl border border-zinc-800/90 bg-[#090b10] shadow-2xl">
      {/* Top HUD bar */}
      <div className="flex items-center justify-between border-b border-zinc-800/80 bg-[#0b0e15]/90 px-4 py-2.5 text-xs">
        <div className="flex items-center gap-2.5">
          <span
            className={`h-2 w-2 rounded-full ${
              wsConnected && status?.camera.connected
                ? "bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.85)]"
                : "bg-zinc-600"
            }`}
          />
          <span className="font-medium tracking-wide text-zinc-200 uppercase">
            {STATE_LABELS[state] ?? state}
          </span>
          {status && status.progress > 0 && status.progress < 1 && (
            <span className="rounded bg-red-950/70 px-2 py-0.5 font-mono text-[11px] text-red-300 border border-red-900/50">
              {Math.round(status.progress * 100)}%
            </span>
          )}
        </div>

        <div className="flex items-center gap-4 font-mono text-[11px] text-zinc-400">
          <span className="flex items-center gap-1.5">
            <Feather className="h-3.5 w-3.5 text-zinc-500" />
            {status?.active_crows ?? 0} crows
          </span>
          <span>{status ? `${status.fps.toFixed(1)} FPS` : "-- FPS"}</span>
          <span>{status ? `${status.latency_ms.toFixed(0)} ms` : "-- ms"}</span>
          <span className="flex items-center gap-1 text-zinc-500">
            <Radio className={`h-3.5 w-3.5 ${wsConnected ? "text-emerald-500" : "text-zinc-600"}`} />
            {wsConnected ? "LIVE" : "OFFLINE"}
          </span>
        </div>
      </div>

      {/* 16:9 Preview Canvas */}
      <div className="relative aspect-video w-full bg-[#050608] flex items-center justify-center">
        {frameSrc ? (
          <img
            src={frameSrc}
            alt="Kuro Live Webcam Feed"
            className="h-full w-full object-contain"
          />
        ) : (
          <div className="flex flex-col items-center gap-3 text-zinc-500">
            <Camera className="h-10 w-10 stroke-[1.4] text-zinc-700" />
            <p className="text-sm tracking-wide">
              {status?.error
                ? status.error
                : "Waiting for webcam stream..."}
            </p>
          </div>
        )}

        {/* Corner framing reticles */}
        <div className="pointer-events-none absolute inset-3">
          <div className="absolute top-0 left-0 h-4 w-4 border-t border-l border-red-800/60" />
          <div className="absolute top-0 right-0 h-4 w-4 border-t border-r border-red-800/60" />
          <div className="absolute bottom-0 left-0 h-4 w-4 border-b border-l border-red-800/60" />
          <div className="absolute bottom-0 right-0 h-4 w-4 border-b border-r border-red-800/60" />
        </div>
      </div>

      {/* Bottom footer bar */}
      <div className="flex items-center justify-between border-t border-zinc-800/70 bg-[#0b0e15]/70 px-4 py-2 text-[11px] text-zinc-500">
        <span>
          Background:{" "}
          <span className="text-zinc-300">
            {status?.clean_background_captured
              ? "Clean frame locked"
              : "Adaptive estimation active"}
          </span>
        </span>
        <span className="font-mono">
          Shortcuts: <kbd className="rounded bg-zinc-800 px-1.5 py-0.5 text-zinc-300">Space</kbd> Trigger
          {" · "}
          <kbd className="rounded bg-zinc-800 px-1.5 py-0.5 text-zinc-300">R</kbd> Reset
        </span>
      </div>
    </div>
  );
}
