import { useCallback, useEffect, useRef, useState } from "react";
import { ActivationPanel } from "./components/ActivationPanel";
import { EffectControls } from "./components/EffectControls";
import { SystemTelemetry } from "./components/SystemTelemetry";
import { VideoStage } from "./components/VideoStage";
import { VirtualCamGuide } from "./components/VirtualCamGuide";
import { useKuroStream } from "./hooks/useKuroStream";
import { kuroApi } from "./services/api";
import type { CameraInfo, EffectSettings } from "./types/kuro";

const DEFAULT_SETTINGS: EffectSettings = {
  crow_density: 1.0,
  crow_flight_speed: 1.0,
  wing_animation_speed: 1.0,
  disintegration_duration: 4.5,
  feather_density: 1.0,
  flight_dispersion: 1.0,
  flock_intensity: 1.0,
};

function CrowCrest() {
  return (
    <svg
      viewBox="0 0 32 32"
      className="h-6 w-6 text-red-500"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M5 22C9 17 13 13 18 11L25 8L22 13C24 14 26 16 27 18C22 17 18 18 15 21C12 24 8 25 4 25L8 22H5Z"
        fill="currentColor"
        fillOpacity="0.9"
      />
      <circle cx="20.5" cy="11.5" r="1.1" fill="#06070a" />
    </svg>
  );
}

export function App() {
  const { frameSrc, status, wsConnected } = useKuroStream();
  const [settings, setSettings] = useState<EffectSettings>(DEFAULT_SETTINGS);
  const [cameras, setCameras] = useState<CameraInfo[]>([]);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const settingsTimer = useRef<number | null>(null);

  useEffect(() => {
    kuroApi.getSettings().then(setSettings).catch(() => {});
    kuroApi
      .getCameras()
      .then((res) => setCameras(res.cameras))
      .catch(() => {});
  }, []);

  const handleTrigger = useCallback(async () => {
    setBusy(true);
    setActionError(null);
    try {
      await kuroApi.triggerEffect();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Trigger failed");
    } finally {
      setBusy(false);
    }
  }, []);

  const handleReset = useCallback(async () => {
    setBusy(true);
    setActionError(null);
    try {
      await kuroApi.resetEffect();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Reset failed");
    } finally {
      setBusy(false);
    }
  }, []);

  const handleToggleGesture = useCallback(async (enabled: boolean) => {
    setActionError(null);
    try {
      if (enabled) {
        await kuroApi.enableGesture();
      } else {
        await kuroApi.disableGesture();
      }
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Toggle failed");
    }
  }, []);

  const handleCameraChange = useCallback(async (index: number) => {
    setActionError(null);
    try {
      await kuroApi.selectCamera(index);
      const res = await kuroApi.getCameras();
      setCameras(res.cameras);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Camera switch failed");
    }
  }, []);

  const handleSettingsChange = useCallback((updated: EffectSettings) => {
    setSettings(updated);
    if (settingsTimer.current !== null) {
      clearTimeout(settingsTimer.current);
    }
    settingsTimer.current = window.setTimeout(() => {
      kuroApi.updateSettings(updated).catch(() => {});
    }, 90);
  }, []);

  // Keyboard shortcuts: Space to trigger, R to reset
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      if (e.code === "Space") {
        e.preventDefault();
        handleTrigger();
      } else if (e.key === "r" || e.key === "R") {
        e.preventDefault();
        handleReset();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleTrigger, handleReset]);

  return (
    <div className="min-h-screen bg-[#06070a] text-zinc-100">
      {/* Header */}
      <header className="border-b border-zinc-800/80 bg-[#080a0f]/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between px-5 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-red-900/50 bg-[#0f131d]">
              <CrowCrest />
            </div>
            <div>
              <h1 className="text-sm font-semibold tracking-widest text-zinc-100 uppercase">
                Kuro
              </h1>
              <p className="text-[11px] text-zinc-500">
                Real-Time Crow Disintegration Engine
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 text-xs text-zinc-400">
              <span>Camera</span>
              <select
                value={status?.camera.index ?? 0}
                onChange={(e) => handleCameraChange(Number(e.target.value))}
                className="rounded-md border border-zinc-800 bg-[#0d111a] px-2.5 py-1.5 text-xs text-zinc-200 outline-none focus:border-red-700"
              >
                {cameras.length > 0 ? (
                  cameras.map((cam) => (
                    <option key={cam.index} value={cam.index}>
                      {cam.name}
                    </option>
                  ))
                ) : (
                  <option value={0}>Camera 0</option>
                )}
              </select>
            </label>
          </div>
        </div>
      </header>

      {/* Main Workspace */}
      <main className="mx-auto grid max-w-[1440px] grid-cols-1 gap-5 px-5 py-5 lg:grid-cols-12">
        <div className="space-y-3 lg:col-span-8">
          <VideoStage
            frameSrc={frameSrc}
            status={status}
            wsConnected={wsConnected}
          />
          {actionError && (
            <div className="rounded-lg border border-red-900/70 bg-red-950/40 px-3.5 py-2 text-xs text-red-300">
              {actionError}
            </div>
          )}
        </div>

        <aside className="space-y-4 lg:col-span-4">
          <ActivationPanel
            status={status}
            onTrigger={handleTrigger}
            onReset={handleReset}
            onToggleGesture={handleToggleGesture}
            busy={busy}
          />
          <EffectControls settings={settings} onChange={handleSettingsChange} />
          <SystemTelemetry status={status} />
          <VirtualCamGuide />
        </aside>
      </main>
    </div>
  );
}

export default App;
