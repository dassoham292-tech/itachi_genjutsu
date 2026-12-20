from __future__ import annotations

import threading
import time
from typing import Any
import cv2
import numpy as np
import queue
from backend.camera.camera_manager import CameraManager
from backend.config import CROWS_SPRITES_DIR, FEATHERS_DIR, AppConfig, config as default_config
from backend.core.effect_controller import ACTIVE_EFFECT_STATES, DisintegrationController
from backend.core.state_manager import AppState, StateManager
from backend.effects.compositor import BackgroundCompositor
from backend.effects.crow_engine import CrowEngine
from backend.effects.crow_sprite import CrowAssetLibrary
from backend.effects.disintegration import DisintegrationEngine
from backend.effects.feather_engine import FeatherEngine
from backend.utils.logging import logger
from backend.utils.performance import PerformanceMonitor
from backend.vision.ram_gesture_detector import GestureResult, RamGestureDetector
from backend.vision.segmentation import PersonSegmenter
from backend.virtual_camera.output import VirtualCameraOutput


class VideoPipeline:
    """
    Runs webcam capture, segmentation, Ram gesture detection, crow disintegration,
    and virtual camera output in a dedicated worker thread independent of FastAPI's event loop.
    """

    def __init__(self, cfg: AppConfig | None = None, auto_open_camera: bool = True) -> None:
        self._cfg = cfg or default_config
        self._auto_open_camera = auto_open_camera

        self.state_manager = StateManager()
        self.camera = CameraManager(
            width=self._cfg.target_width,
            height=self._cfg.target_height,
            fps=self._cfg.target_fps,
        )
        self.segmenter = PersonSegmenter(self._cfg.selfie_segmenter_model)
        self.gesture_detector = RamGestureDetector(
            model_path=self._cfg.hand_landmarker_model,
            hold_seconds=self._cfg.gesture_hold_seconds,
            cooldown_seconds=self._cfg.gesture_cooldown_seconds,
        )
        self.assets = CrowAssetLibrary(CROWS_SPRITES_DIR, FEATHERS_DIR)
        self.crow_engine = CrowEngine(self.assets)
        self.feather_engine = FeatherEngine(self.assets)
        self.disintegration_engine = DisintegrationEngine()
        self.compositor = BackgroundCompositor()
        self.controller = DisintegrationController(
            state_manager=self.state_manager,
            crow_engine=self.crow_engine,
            feather_engine=self.feather_engine,
            disintegration_engine=self.disintegration_engine,
            compositor=self.compositor,
        )
        self.virtual_cam = VirtualCameraOutput(
            width=self._cfg.target_width,
            height=self._cfg.target_height,
            fps=self._cfg.target_fps,
        )
        self.perf = PerformanceMonitor()

        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._frame_lock = threading.Lock()
        self._latest_jpeg: bytes | None = None
        self._latest_frame: np.ndarray | None = None
        self._latest_mask: np.ndarray | None = None
        self._latest_gesture = GestureResult(
            detected=False,
            confidence=0.0,
            hold_progress=0.0,
            triggered=False,
            hands_visible=0,
            reason="Initializing",
            landmarks_px=[],
        )
        self._frame_seq: int = 0
        self._commands: "queue.SimpleQueue[str]" = queue.SimpleQueue()

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return

        if self._auto_open_camera:
            opened = self.camera.open(self._cfg.camera_index)
            if opened:
                w, h = self.camera.resolution
                if self._cfg.enable_virtual_cam:
                    self.virtual_cam.start(w, h, self._cfg.target_fps)
                self.state_manager.set_state(
                    AppState.DETECTING_GESTURE
                    if self.state_manager.gesture_enabled
                    else AppState.CAMERA_READY
                )
            else:
                self.state_manager.set_state(
                    AppState.ERROR,
                    error=f"Could not open webcam index {self._cfg.camera_index}",
                )
        else:
            self.state_manager.set_state(AppState.CAMERA_READY)

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="kuro-cv-pipeline", daemon=True)
        self._thread.start()
        logger.info("VideoPipeline thread started")

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None
        self.virtual_cam.stop()
        self.camera.release()
        self.segmenter.close()
        self.gesture_detector.close()
        logger.info("VideoPipeline stopped")

    def select_camera(self, index: int) -> bool:
        ok = self.camera.open(index)
        if ok:
            w, h = self.camera.resolution
            if self._cfg.enable_virtual_cam:
                self.virtual_cam.start(w, h, self._cfg.target_fps)
            self.segmenter.reset_temporal_state()
            self.segmenter.reset_temporal_state()
            self._commands.put("reset")   # controller.reset() also clears the compositor and sets state
            return True
            return True
        self.state_manager.set_state(AppState.ERROR, error=f"Failed to open camera {index}")
        return False

    def trigger_effect(self) -> bool:
        if not self.segmenter.is_ready or not self.controller.can_trigger():
            return False
        self._commands.put("trigger")
        return True

    def reset_effect(self) -> None:
        self._commands.put("reset")

    def _drain_commands(self, frame, mask) -> None:
        while True:
            try:
                cmd = self._commands.get_nowait()
            except queue.Empty:
                return
            if cmd == "trigger" and frame is not None:
                self.controller.trigger(frame, mask)
            elif cmd == "reset":
                self.gesture_detector.reset()
                self.controller.reset()

    def set_gesture_enabled(self, enabled: bool) -> None:
        self.state_manager.gesture_enabled = enabled
        if self.state_manager.state in (AppState.CAMERA_READY, AppState.DETECTING_GESTURE, AppState.RAM_DETECTED):
            self.state_manager.set_state(
                AppState.DETECTING_GESTURE if enabled else AppState.CAMERA_READY
            )

    def get_latest_jpeg(self) -> tuple[int, bytes | None]:
        with self._frame_lock:
            return self._frame_seq, self._latest_jpeg

    def get_status(self) -> dict[str, Any]:
        with self._frame_lock:
            g = self._latest_gesture
        return {
            "state": self.state_manager.state.value,
            "error": self.state_manager.error_message,
            "progress": self.controller.progress,
            "clean_background_captured": self.controller.clean_background_captured,
            "active_crows": self.crow_engine.active_count,
            "active_feathers": self.feather_engine.active_count,
            "fps": self.perf.fps,
            "latency_ms": self.perf.latency_ms,
            "camera": {
                "connected": self.camera.is_connected,
                "index": self.camera.current_index,
                "resolution": list(self.camera.resolution),
            },
            "segmentation": {
                "ready": self.segmenter.is_ready,
                "error": self.segmenter.error,
            },
            "gesture": {
                "enabled": self.state_manager.gesture_enabled,
                "ready": self.gesture_detector.is_ready,
                "detected": g.detected,
                "confidence": g.confidence,
                "hold_progress": g.hold_progress,
                "hands_visible": g.hands_visible,
                "reason": g.reason,
                "error": self.gesture_detector.error,
            },
            "assets": {
                "ready": self.assets.is_ready,
                "crow_frames": len(self.assets.crow_frames),
                "feather_sprites": len(self.assets.feather_sprites),
                "error": self.assets.error,
            },
            "virtual_camera": {
                "active": self.virtual_cam.is_active,
                "device": self.virtual_cam.device_name,
                "error": self.virtual_cam.error,
            },
        }

    def _encode_preview(self, frame_bgr: np.ndarray) -> bytes | None:
        h, w = frame_bgr.shape[:2]
        max_w = self._cfg.preview_max_width
        preview = frame_bgr
        if w > max_w:
            scale = max_w / float(w)
            preview = cv2.resize(
                frame_bgr, (max_w, int(h * scale)), interpolation=cv2.INTER_AREA
            )
        ok, buf = cv2.imencode(
            ".jpg",
            preview,
            [int(cv2.IMWRITE_JPEG_QUALITY), self._cfg.preview_jpeg_quality],
        )
        return buf.tobytes() if ok else None

    @staticmethod
    def _draw_hand_overlay(frame: np.ndarray, gesture: GestureResult) -> None:
        color = (48, 48, 220) if gesture.detected else (150, 155, 168)
        for hand_pts in gesture.landmarks_px:
            for pt in hand_pts:
                cv2.circle(frame, pt, 3, color, -1, lineType=cv2.LINE_AA)

    def _run_loop(self) -> None:
        target_interval = 1.0 / max(1, self._cfg.target_fps)
        frame_counter = 0

        while not self._stop_event.is_set():
            t0 = self.perf.start_frame()
            try:
                ok, frame = self.camera.read()
                if not ok or frame is None:
                    time.sleep(0.03)
                    continue
    
                frame_counter += 1
                state = self.state_manager.state
    
                # Skip heavy segmentation after disintegration finishes
                person_mask: np.ndarray | None = None
                if state not in (AppState.COMPLETED, AppState.FLOCK_DEPARTURE):
                    person_mask = self.segmenter.segment(frame)
    
                # Handle deferred manual trigger
                self._drain_commands(frame, person_mask)
                state = self.state_manager.state
    
                # Gesture recognition only when idle/detecting and enabled
                gesture_res = GestureResult(
                    detected=False,
                    confidence=0.0,
                    hold_progress=0.0,
                    triggered=False,
                    hands_visible=0,
                    reason="Effect active" if state in ACTIVE_EFFECT_STATES else "Gesture paused",
                    landmarks_px=[],
                )
                if (
                    self.state_manager.gesture_enabled
                    and state in (AppState.CAMERA_READY, AppState.DETECTING_GESTURE, AppState.RAM_DETECTED)
                ):
                    gesture_res = self._latest_gesture
                    # Run every frame unless latency spikes, then skip alternate frames
                    if self.perf.latency_ms < 35.0 or (frame_counter % 2 == 0):
                        gesture_res = self.gesture_detector.detect(frame)
                        if gesture_res.triggered:
                            self.controller.trigger(frame, person_mask)
                        elif gesture_res.detected:
                            self.state_manager.set_state(AppState.RAM_DETECTED)
                        elif state == AppState.RAM_DETECTED:
                            self.state_manager.set_state(AppState.DETECTING_GESTURE)
    
                output = self.controller.process_frame(frame, person_mask)
    
                if (
                    self.state_manager.gesture_enabled
                    and self.state_manager.state in (AppState.DETECTING_GESTURE, AppState.RAM_DETECTED)
                    and gesture_res.landmarks_px
                ):
                    self._draw_hand_overlay(output, gesture_res)
    
                self.virtual_cam.send(output)
                jpeg = self._encode_preview(output)
    
                with self._frame_lock:
                    self._latest_frame = frame
                    self._latest_mask = person_mask
                    self._latest_gesture = gesture_res
                    if jpeg is not None:
                        self._latest_jpeg = jpeg
                        self._frame_seq += 1
            except Exception:
                logger.exception("Pipeline frame failed")
                self.state_manager.set_state(AppState.ERROR, error="Pipeline error. Press reset.")
                time.sleep(0.1)
                continue

            self.perf.end_frame(t0)

            elapsed = time.perf_counter() - t0
            if elapsed < target_interval:
                time.sleep(target_interval - elapsed)
