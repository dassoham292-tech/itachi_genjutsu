from __future__ import annotations

import platform
import threading
from typing import Any
import cv2
import numpy as np

from backend.utils.logging import logger


class CameraManager:
    """Manages webcam discovery, selection, frame capture, and cleanup."""

    def __init__(self, width: int = 1280, height: int = 720, fps: int = 30) -> None:
        self._lock = threading.Lock()
        self._cap: cv2.VideoCapture | None = None
        self._camera_index: int = -1
        self._width = width
        self._height = height
        self._fps = fps
        self._actual_width = 0
        self._actual_height = 0
        self._connected = False
        self._fail_count = 0

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def current_index(self) -> int:
        return self._camera_index

    @property
    def resolution(self) -> tuple[int, int]:
        return (self._actual_width, self._actual_height)

    def _open_capture(self, index: int) -> cv2.VideoCapture:
        if platform.system() == "Windows":
            cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if cap.isOpened():
                return cap
            cap.release()
        return cv2.VideoCapture(index)

    def open(self, index: int = 0) -> bool:
        with self._lock:
            self._release_unlocked()
            cap = self._open_capture(index)
            if not cap.isOpened():
                logger.warning("Failed to open camera index %d", index)
                cap.release()
                self._connected = False
                self._camera_index = -1
                return False

            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
            cap.set(cv2.CAP_PROP_FPS, self._fps)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            self._cap = cap
            self._camera_index = index
            self._actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or self._width
            self._actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or self._height
            self._connected = True
            logger.info(
                "Camera %d opened (%dx%d)",
                index,
                self._actual_width,
                self._actual_height,
            )
            return True

    def read(self) -> tuple[bool, np.ndarray | None]:
        with self._lock:
            if self._cap is None or not self._cap.isOpened():
                self._connected = False
                return False, None
            ok, frame = self._cap.read()
            if not ok or frame is None:
                self._fail_count += 1
                if self._fail_count > 60:      # ~2 s of failed reads
                    self._connected = False
                return False, None
            self._fail_count = 0
            self._connected = True
            return True, cv2.flip(frame, 1)

    def list_cameras(self, max_index: int = 4) -> list[dict[str, Any]]:
        cameras: list[dict[str, Any]] = []
        with self._lock:
            active_idx = self._camera_index if self._connected else -1

        for idx in range(max_index):
            if idx == active_idx:
                cameras.append(
                    {
                        "index": idx,
                        "name": f"Camera {idx}",
                        "available": True,
                        "active": True,
                    }
                )
                continue
            cap = self._open_capture(idx)
            available = cap.isOpened()
            cap.release()
            if available:
                cameras.append(
                    {
                        "index": idx,
                        "name": f"Camera {idx}",
                        "available": True,
                        "active": False,
                    }
                )
        return cameras

    def _release_unlocked(self) -> None:
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception as exc:
                logger.warning("Error releasing camera: %s", exc)
            self._cap = None
        self._connected = False

    def release(self) -> None:
        with self._lock:
            self._release_unlocked()
            logger.info("Camera released")
