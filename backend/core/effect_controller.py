from __future__ import annotations

import time
import numpy as np

from backend.core.state_manager import AppState, EffectSettings, StateManager
from backend.effects.compositor import BackgroundCompositor
from backend.effects.crow_engine import CrowEngine
from backend.effects.disintegration import DisintegrationEngine
from backend.effects.feather_engine import FeatherEngine
from backend.utils.logging import logger


ACTIVE_EFFECT_STATES = {
    AppState.BACKGROUND_CAPTURE,
    AppState.TRANSFORMATION_STARTED,
    AppState.CROW_DISINTEGRATION,
    AppState.FLOCK_DEPARTURE,
    AppState.COMPLETED,
    AppState.RESETTING,
}


class DisintegrationController:
    """Coordinates effect states, disintegration timing, crow/feather spawning, and resets."""

    def __init__(
        self,
        state_manager: StateManager,
        crow_engine: CrowEngine,
        feather_engine: FeatherEngine,
        disintegration_engine: DisintegrationEngine,
        compositor: BackgroundCompositor,
    ) -> None:
        self._state_mgr = state_manager
        self._crows = crow_engine
        self._feathers = feather_engine
        self._disintegration = disintegration_engine
        self._compositor = compositor

        self._phase_start_time: float = 0.0
        self._last_step_time: float = 0.0
        self._progress: float = 0.0
        self._activation_duration: float = 0.35
        self._departure_max_duration: float = 3.5
        self._clean_bg_captured: bool = False

    @property
    def progress(self) -> float:
        return round(self._progress, 3)

    @property
    def clean_background_captured(self) -> bool:
        return self._clean_bg_captured

    def can_trigger(self) -> bool:
        return self._state_mgr.state not in ACTIVE_EFFECT_STATES and self._state_mgr.state != AppState.ERROR

    def trigger(
        self,
        frame_bgr: np.ndarray,
        person_mask: np.ndarray | None,
        now: float | None = None,
    ) -> bool:
        if not self.can_trigger():
            return False

        ts = time.monotonic() if now is None else now
        self._state_mgr.set_state(AppState.BACKGROUND_CAPTURE)
        self._clean_bg_captured = self._compositor.capture_clean_background(frame_bgr, person_mask)

        # Fallback mask if segmentation returned None (e.g., model missing)
        if person_mask is None:
            h, w = frame_bgr.shape[:2]
            fallback = np.zeros((h, w), dtype=np.float32)
            fallback[int(h * 0.12) : int(h * 0.95), int(w * 0.25) : int(w * 0.75)] = 1.0
            person_mask = fallback

        self._disintegration.prepare(person_mask)
        self._crows.clear()
        self._feathers.clear()
        self._progress = 0.0
        self._phase_start_time = ts
        self._last_step_time = ts
        self._state_mgr.set_state(AppState.TRANSFORMATION_STARTED)
        logger.info("Disintegration triggered (clean_bg=%s)", self._clean_bg_captured)
        return True

    def reset(self) -> None:
        self._state_mgr.set_state(AppState.RESETTING)
        self._crows.clear()
        self._feathers.clear()
        self._disintegration.reset()
        self._compositor.reset()
        self._progress = 0.0
        self._clean_bg_captured = False
        next_state = (
            AppState.DETECTING_GESTURE if self._state_mgr.gesture_enabled else AppState.CAMERA_READY
        )
        self._state_mgr.set_state(next_state)
        logger.info("Disintegration reset -> %s", next_state.value)

    def process_frame(
        self,
        frame_bgr: np.ndarray,
        person_mask: np.ndarray | None,
        now: float | None = None,
    ) -> np.ndarray:
        ts = time.monotonic() if now is None else now
        dt = max(0.001, ts - self._last_step_time) if self._last_step_time > 0 else 1.0 / 30.0
        self._last_step_time = ts

        h, w = frame_bgr.shape[:2]
        settings: EffectSettings = self._state_mgr.get_settings()
        state = self._state_mgr.state

        if state == AppState.TRANSFORMATION_STARTED:
            elapsed = ts - self._phase_start_time
            if elapsed >= self._activation_duration:
                self._state_mgr.set_state(AppState.CROW_DISINTEGRATION)
                self._phase_start_time = ts
            # Subtle dark crimson vignette pulse during activation
            output = frame_bgr.copy()
            pulse = float(np.sin(min(1.0, elapsed / self._activation_duration) * np.pi))
            if pulse > 0.01:
                tint = np.zeros_like(output)
                tint[:, :, 2] = 45  # subtle crimson
                output = np.clip(
                    output.astype(np.float32) * (1.0 - 0.18 * pulse) + tint * (0.35 * pulse),
                    0,
                    255,
                ).astype(np.uint8)
            return output

        if state == AppState.CROW_DISINTEGRATION:
            elapsed = ts - self._phase_start_time
            duration = max(0.5, settings.disintegration_duration)
            self._progress = float(np.clip(elapsed / duration, 0.0, 1.0))

            person_alpha, spawn_points = self._disintegration.step(person_mask, self._progress)

            # Spawn crows & feathers proportional to newly dissolved area and user settings
            if len(spawn_points) > 0:
                crow_count = max(1, int(round(3 * settings.crow_density)))
                self._crows.spawn_from_points(spawn_points, crow_count, settings, w, h)
                feather_count = max(0, int(round(4 * settings.feather_density)))
                self._feathers.spawn_from_points(spawn_points, feather_count, settings)

            self._crows.update(dt, w, h, settings)
            self._feathers.update(dt, w, h)

            output = self._compositor.composite(
                live_frame_bgr=frame_bgr,
                person_alpha=person_alpha,
                disintegration_active=True,
                completed=False,
            )
            self._feathers.render(output)
            self._crows.render(output)

            if self._progress >= 1.0:
                self._state_mgr.set_state(AppState.FLOCK_DEPARTURE)
                self._phase_start_time = ts
            return output

        if state == AppState.FLOCK_DEPARTURE:
            self._crows.update(dt, w, h, settings)
            self._feathers.update(dt, w, h)
            output = self._compositor.composite(
                live_frame_bgr=frame_bgr,
                person_alpha=None,
                disintegration_active=False,
                completed=True,
            )
            self._feathers.render(output)
            self._crows.render(output)

            elapsed = ts - self._phase_start_time
            if (
                self._crows.active_count == 0 and self._feathers.active_count == 0
            ) or elapsed >= self._departure_max_duration:
                self._crows.clear()
                self._feathers.clear()
                self._state_mgr.set_state(AppState.COMPLETED)
            return output

        if state == AppState.COMPLETED:
            return self._compositor.composite(
                live_frame_bgr=frame_bgr,
                person_alpha=None,
                disintegration_active=False,
                completed=True,
            )

        # Idle / detecting states: continuously refine running background estimate
        self._compositor.update_background_estimate(frame_bgr, person_mask)
        return frame_bgr.copy()
