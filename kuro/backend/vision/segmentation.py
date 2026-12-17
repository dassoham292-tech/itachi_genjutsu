from __future__ import annotations

from pathlib import Path
import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python import vision
import numpy as np

from backend.utils.logging import logger


class PersonSegmenter:
    """Real-time person segmentation using MediaPipe ImageSegmenter with temporal smoothing."""

    def __init__(
        self,
        model_path: str | Path,
        temporal_alpha: float = 0.65,
        threshold: float = 0.45,
    ) -> None:
        self._model_path = Path(model_path)
        self._temporal_alpha = float(np.clip(temporal_alpha, 0.1, 1.0))
        self._threshold = float(threshold)
        self._segmenter: vision.ImageSegmenter | None = None
        self._prev_mask: np.ndarray | None = None
        self._ready = False
        self._error: str | None = None
        self._morph_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

        self._initialize()

    def _initialize(self) -> None:
        if not self._model_path.exists():
            self._error = f"Segmentation model not found: {self._model_path}"
            logger.error(self._error)
            return
        try:
            options = vision.ImageSegmenterOptions(
                base_options=BaseOptions(model_asset_path=str(self._model_path)),
                running_mode=vision.RunningMode.IMAGE,
                output_category_mask=False,
                output_confidence_masks=True,
            )
            self._segmenter = vision.ImageSegmenter.create_from_options(options)
            self._ready = True
            logger.info("PersonSegmenter initialized with %s", self._model_path.name)
        except Exception as exc:
            self._error = f"Failed to initialize PersonSegmenter: {exc}"
            logger.exception(self._error)

    @property
    def is_ready(self) -> bool:
        return self._ready and self._segmenter is not None

    @property
    def error(self) -> str | None:
        return self._error

    def reset_temporal_state(self) -> None:
        self._prev_mask = None

    def segment(self, frame_bgr: np.ndarray) -> np.ndarray | None:
        """Return a temporally smoothed float32 foreground mask in [0.0, 1.0], or None if unavailable."""
        if not self.is_ready or self._segmenter is None:
            return None

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._segmenter.segment(mp_image)

        if not result.confidence_masks:
            return None

        # Selfie segmenter outputs 1 mask (foreground) or 2 masks (bg, fg)
        if len(result.confidence_masks) == 1:
            raw_mask = result.confidence_masks[0].numpy_view()
        else:
            raw_mask = result.confidence_masks[1].numpy_view()

        mask = np.asarray(raw_mask, dtype=np.float32)
        if mask.ndim == 3:
            mask = mask[:, :, 0]

        h, w = frame_bgr.shape[:2]
        if mask.shape != (h, w):
            mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR)

        return self.smooth_mask(mask)

    def smooth_mask(self, raw_mask: np.ndarray) -> np.ndarray:
        """Apply temporal EMA smoothing, morphological cleanup, and soft edge feathering."""
        mask = np.clip(raw_mask.astype(np.float32), 0.0, 1.0)

        if self._prev_mask is not None and self._prev_mask.shape == mask.shape:
            mask = self._temporal_alpha * mask + (1.0 - self._temporal_alpha) * self._prev_mask
        self._prev_mask = mask.copy()

        # Clean small holes and isolated specks without destroying hair contours
        binary = (mask >= self._threshold).astype(np.uint8) * 255
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, self._morph_kernel)
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, self._morph_kernel)
        soft_binary = cv2.GaussianBlur(binary.astype(np.float32) / 255.0, (9, 9), 2.5)

        # Blend original confidence with cleaned silhouette for natural hair/clothing edges
        refined = np.clip(0.55 * mask + 0.45 * soft_binary, 0.0, 1.0)
        return refined

    def close(self) -> None:
        if self._segmenter is not None:
            try:
                self._segmenter.close()
            except Exception:
                pass
            self._segmenter = None
            self._ready = False
