import { Sliders } from "lucide-react";
import type { EffectSettings } from "../types/kuro";

interface EffectControlsProps {
  settings: EffectSettings;
  onChange: (updated: EffectSettings) => void;
}

const SLIDERS: Array<{
  key: keyof EffectSettings;
  label: string;
  min: number;
  max: number;
  step: number;
  unit?: string;
}> = [
  { key: "crow_density", label: "Crow Density", min: 0.2, max: 2.5, step: 0.1, unit: "x" },
  { key: "crow_flight_speed", label: "Flight Speed", min: 0.3, max: 2.5, step: 0.1, unit: "x" },
  { key: "wing_animation_speed", label: "Wing Flap Speed", min: 0.3, max: 2.5, step: 0.1, unit: "x" },
  { key: "disintegration_duration", label: "Disintegration Duration", min: 1.5, max: 12.0, step: 0.5, unit: "s" },
  { key: "feather_density", label: "Feather Density", min: 0.0, max: 2.5, step: 0.1, unit: "x" },
  { key: "flight_dispersion", label: "Flight Dispersion", min: 0.2, max: 2.5, step: 0.1, unit: "x" },
  { key: "flock_intensity", label: "Flock Turbulence", min: 0.2, max: 2.5, step: 0.1, unit: "x" },
];

export function EffectControls({ settings, onChange }: EffectControlsProps) {
  return (
    <section className="rounded-xl border border-zinc-800/90 bg-[#0b0e15] p-4 shadow-lg">
      <div className="mb-3.5 flex items-center gap-2">
        <Sliders className="h-4 w-4 text-red-500" />
        <h2 className="text-xs font-semibold tracking-wider text-zinc-200 uppercase">
          Disintegration Parameters
        </h2>
      </div>

      <div className="space-y-3">
        {SLIDERS.map((s) => {
          const val = settings[s.key];
          return (
            <div key={s.key}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="text-zinc-400">{s.label}</span>
                <span className="font-mono text-[11px] text-zinc-200">
                  {val.toFixed(1)}
                  {s.unit ?? ""}
                </span>
              </div>
              <input
                type="range"
                min={s.min}
                max={s.max}
                step={s.step}
                value={val}
                onChange={(e) =>
                  onChange({
                    ...settings,
                    [s.key]: parseFloat(e.target.value),
                  })
                }
                className="h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-zinc-800"
              />
            </div>
          );
        })}
      </div>
    </section>
  );
}
