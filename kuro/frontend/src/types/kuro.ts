export type AppState =
  | "INITIALIZING"
  | "CAMERA_READY"
  | "DETECTING_GESTURE"
  | "RAM_DETECTED"
  | "BACKGROUND_CAPTURE"
  | "TRANSFORMATION_STARTED"
  | "CROW_DISINTEGRATION"
  | "FLOCK_DEPARTURE"
  | "COMPLETED"
  | "RESETTING"
  | "ERROR";

export interface EffectSettings {
  crow_density: number;
  crow_flight_speed: number;
  wing_animation_speed: number;
  disintegration_duration: number;
  feather_density: number;
  flight_dispersion: number;
  flock_intensity: number;
}

export interface CameraInfo {
  index: number;
  name: string;
  available: boolean;
  active: boolean;
}

export interface SystemStatus {
  state: AppState;
  error: string | null;
  progress: number;
  clean_background_captured: boolean;
  active_crows: number;
  active_feathers: number;
  fps: number;
  latency_ms: number;
  camera: {
    connected: boolean;
    index: number;
    resolution: [number, number];
  };
  segmentation: {
    ready: boolean;
    error: string | null;
  };
  gesture: {
    enabled: boolean;
    ready: boolean;
    detected: boolean;
    confidence: number;
    hold_progress: number;
    hands_visible: number;
    reason: string;
    error: string | null;
  };
  assets: {
    ready: boolean;
    crow_frames: number;
    feather_sprites: number;
    error: string | null;
  };
  virtual_camera: {
    active: boolean;
    device: string | null;
    error: string | null;
  };
}
