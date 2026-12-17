import type { CameraInfo, EffectSettings } from "../types/kuro";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const kuroApi = {
  getCameras: () => request<{ cameras: CameraInfo[] }>("/api/cameras"),
  selectCamera: (index: number) =>
    request<{ ok: boolean; message: string; state: string }>("/api/camera/select", {
      method: "POST",
      body: JSON.stringify({ index }),
    }),
  triggerEffect: () =>
    request<{ ok: boolean; message: string; state: string }>("/api/effect/trigger", {
      method: "POST",
    }),
  resetEffect: () =>
    request<{ ok: boolean; message: string; state: string }>("/api/effect/reset", {
      method: "POST",
    }),
  getSettings: () => request<EffectSettings>("/api/settings"),
  updateSettings: (settings: EffectSettings) =>
    request<EffectSettings>("/api/settings", {
      method: "PUT",
      body: JSON.stringify(settings),
    }),
  enableGesture: () =>
    request<{ ok: boolean }>("/api/gesture/enable", { method: "POST" }),
  disableGesture: () =>
    request<{ ok: boolean }>("/api/gesture/disable", { method: "POST" }),
};
