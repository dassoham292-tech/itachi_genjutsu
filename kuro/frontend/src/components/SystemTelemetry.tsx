import { Activity } from "lucide-react";
import type { SystemStatus } from "../types/kuro";

interface SystemTelemetryProps {
  status: SystemStatus | null;
}

function StatusRow({
  label,
  ok,
  detail,
}: {
  label: string;
  ok: boolean;
  detail: string;
}) {
  return (
    <div className="flex items-center justify-between border-b border-zinc-800/50 py-1.5 last:border-none">
      <span className="text-xs text-zinc-400">{label}</span>
      <div className="flex items-center gap-2 text-right">
        <span className="max-w-[170px] truncate font-mono text-[11px] text-zinc-300" title={detail}>
          {detail}
        </span>
        <span
          className={`h-2 w-2 rounded-full ${
            ok ? "bg-emerald-500" : "bg-amber-500"
          }`}
        />
      </div>
    </div>
  );
}

export function SystemTelemetry({ status }: SystemTelemetryProps) {
  if (!status) {
    return (
      <section className="rounded-xl border border-zinc-800/90 bg-[#0b0e15] p-4 text-xs text-zinc-500">
        Connecting to Kuro backend...
      </section>
    );
  }

  return (
    <section className="rounded-xl border border-zinc-800/90 bg-[#0b0e15] p-4 shadow-lg">
      <div className="mb-2.5 flex items-center gap-2">
        <Activity className="h-4 w-4 text-red-500" />
        <h2 className="text-xs font-semibold tracking-wider text-zinc-200 uppercase">
          System Telemetry
        </h2>
      </div>

      <div>
        <StatusRow
          label="Camera"
          ok={status.camera.connected}
          detail={
            status.camera.connected
              ? `Idx ${status.camera.index} (${status.camera.resolution[0]}x${status.camera.resolution[1]})`
              : "Disconnected"
          }
        />
        <StatusRow
          label="Segmentation"
          ok={status.segmentation.ready}
          detail={status.segmentation.ready ? "MediaPipe Ready" : status.segmentation.error ?? "Unavailable"}
        />
        <StatusRow
          label="Gesture Engine"
          ok={status.gesture.ready}
          detail={
            status.gesture.ready
              ? status.gesture.enabled
                ? "Active"
                : "Paused"
              : status.gesture.error ?? "Unavailable"
          }
        />
        <StatusRow
          label="Crow Assets"
          ok={status.assets.ready}
          detail={
            status.assets.ready
              ? `${status.assets.crow_frames} frames · ${status.assets.feather_sprites} feathers`
              : status.assets.error ?? "Missing"
          }
        />
        <StatusRow
          label="Virtual Camera"
          ok={status.virtual_camera.active}
          detail={
            status.virtual_camera.active
              ? status.virtual_camera.device ?? "Active"
              : status.virtual_camera.error ?? "Inactive"
          }
        />
        <StatusRow
          label="Processing Rate"
          ok={status.fps >= 15}
          detail={`${status.fps.toFixed(1)} FPS (${status.latency_ms.toFixed(1)} ms)`}
        />
      </div>
    </section>
  );
}
