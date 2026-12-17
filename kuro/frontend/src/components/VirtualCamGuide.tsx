import { MonitorPlay } from "lucide-react";

export function VirtualCamGuide() {
  return (
    <section className="rounded-xl border border-zinc-800/90 bg-[#0b0e15] p-4 shadow-lg">
      <div className="mb-2 flex items-center gap-2">
        <MonitorPlay className="h-4 w-4 text-red-500" />
        <h2 className="text-xs font-semibold tracking-wider text-zinc-200 uppercase">
          Meeting Virtual Camera
        </h2>
      </div>
      <p className="mb-2 text-[11px] leading-relaxed text-zinc-400">
        On Windows, install <span className="text-zinc-200">OBS Studio</span> (includes OBS Virtual
        Camera) or <span className="text-zinc-200">Unity Capture</span> so{" "}
        <code className="text-zinc-300">pyvirtualcam</code> can publish Kuro&apos;s output.
      </p>
      <ul className="space-y-1 text-[11px] text-zinc-400">
        <li>
          <span className="text-zinc-200 font-medium">Zoom:</span> Video Settings &rarr; Camera &rarr;{" "}
          <em>OBS Virtual Camera</em>
        </li>
        <li>
          <span className="text-zinc-200 font-medium">Google Meet:</span> Settings &rarr; Video &rarr; Camera &rarr;{" "}
          <em>OBS Virtual Camera</em>
        </li>
        <li>
          <span className="text-zinc-200 font-medium">Microsoft Teams:</span> Device Settings &rarr; Camera &rarr;{" "}
          <em>OBS Virtual Camera</em>
        </li>
      </ul>
    </section>
  );
}
