from __future__ import annotations

import threading
import cv2
import numpy as np

from backend.utils.logging import logger

try:
    import pyvirtualcam
except Exception:  # pragma: no cover
    pyvirtualcam = None  # type: ignore[assignment]


class VirtualCameraOutput:
    """Streams composited BGR frames to a virtual webcam device via pyvirtualcam."""

    def __init__(self, width: int = 1280, height: int = 720, fps: int = 30) -> None:
        self._width = width
        self._height = height
        self._fps = fps
        self._lock = threading.Lock()
        self._cam = None
        self._active = False
        self._device_name: str | None = None
        self._error: str | None = None

    @property
    def is_active(self) -> bool:
        with self._lock:
            return self._active and self._cam is not None

    @property
    def device_name(self) -> str | None:
        with self._lock:
            return self._device_name

    @property
    def error(self) -> str | None:
        with self._lock:
            return self._error

    def start(self, width: int | None = None, height: int | None = None, fps: int | None = None) -> bool:
        with self._lock:
            if width:
                self._width = width
            if height:
                self._height = height
            if fps:
                self._fps = fps

            self._stop_unlocked()

            if pyvirtualcam is None:
                self._error = "pyvirtualcam is not installed"
                logger.warning(self._error)
                return False

            try:
                self._cam = pyvirtualcam.Camera(
                    width=self._width,
                    height=self._height,
                    fps=self._fps,
                    fmt=pyvirtualcam.PixelFormat.BGR,
                )
                self._device_name = self._cam.device
                self._active = True
                self._error = None
                logger.info(
                    "Virtual camera started: %s (%dx%d @ %dfps)",
                    self._device_name,
                    self._width,
                    self._height,
                    self._fps,
                )
                return True
            except Exception as exc:
                self._cam = None
                self._active = False
                self._device_name = None
                self._error = str(exc)
                logger.warning("Virtual camera unavailable: %s", exc)
                return False

    def send(self, frame_bgr: np.ndarray) -> None:
        with self._lock:
            if not self._active or self._cam is None:
                return
            try:
                h, w = frame_bgr.shape[:2]
                out = frame_bgr
                if w != self._width or h != self._height:
                    out = cv2.resize(frame_bgr, (self._width, self._height), interpolation=cv2.INTER_LINEAR)
                self._cam.send(out)
            except Exception as exc:
                self._error = str(exc)
                logger.warning("Virtual camera send failed: %s", exc)

    def _stop_unlocked(self) -> None:
        if self._cam is not None:
            try:
                self._cam.close()
            except Exception:
                pass
            self._cam = None
        self._active = False
        self._device_name = None

    def stop(self) -> None:
        with self._lock:
            self._stop_unlocked()
            logger.info("Virtual camera stopped")
