from __future__ import annotations

from enum import Enum
import threading
from pydantic import BaseModel, Field


class AppState(str, Enum):
    INITIALIZING = "INITIALIZING"
    CAMERA_READY = "CAMERA_READY"
    DETECTING_GESTURE = "DETECTING_GESTURE"
    RAM_DETECTED = "RAM_DETECTED"
    BACKGROUND_CAPTURE = "BACKGROUND_CAPTURE"
    TRANSFORMATION_STARTED = "TRANSFORMATION_STARTED"
    CROW_DISINTEGRATION = "CROW_DISINTEGRATION"
    FLOCK_DEPARTURE = "FLOCK_DEPARTURE"
    COMPLETED = "COMPLETED"
    RESETTING = "RESETTING"
    ERROR = "ERROR"


class EffectSettings(BaseModel):
    crow_density: float = Field(default=1.0, ge=0.2, le=2.5)
    crow_flight_speed: float = Field(default=1.0, ge=0.3, le=2.5)
    wing_animation_speed: float = Field(default=1.0, ge=0.3, le=2.5)
    disintegration_duration: float = Field(default=4.5, ge=1.5, le=12.0)
    feather_density: float = Field(default=1.0, ge=0.0, le=2.5)
    flight_dispersion: float = Field(default=1.0, ge=0.2, le=2.5)
    flock_intensity: float = Field(default=1.0, ge=0.2, le=2.5)


class StateManager:
    """Thread-safe container for application state, settings, and error status."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._state = AppState.INITIALIZING
        self._error_message: str | None = None
        self._gesture_enabled: bool = True
        self._settings = EffectSettings()

    @property
    def state(self) -> AppState:
        with self._lock:
            return self._state

    @property
    def error_message(self) -> str | None:
        with self._lock:
            return self._error_message

    @property
    def gesture_enabled(self) -> bool:
        with self._lock:
            return self._gesture_enabled

    @gesture_enabled.setter
    def gesture_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._gesture_enabled = enabled

    def set_state(self, new_state: AppState, error: str | None = None) -> None:
        with self._lock:
            self._state = new_state
            self._error_message = error if new_state == AppState.ERROR else None

    def get_settings(self) -> EffectSettings:
        with self._lock:
            return self._settings.model_copy()

    def update_settings(self, updated: EffectSettings) -> EffectSettings:
        with self._lock:
            self._settings = updated.model_copy()
            return self._settings
