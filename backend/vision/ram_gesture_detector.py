from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import time
from typing import Any, Sequence
import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python import vision
import numpy as np

from backend.utils.logging import logger


@dataclass
class GestureResult:
    detected: bool
    confidence: float
    hold_progress: float  # 0.0 to 1.0
    triggered: bool
    hands_visible: int
    reason: str
    landmarks_px: list[list[tuple[int, int]]]


class RamGestureDetector:
    """
    Detects the Naruto Ram (Hitsuji, 未) two-hand seal using MediaPipe Hands:
    - One hand raises its index and middle fingers vertically while ring & pinky are folded.
    - The second hand wraps around / cradles the raised fingers with its fingers folded.
    - A single-hand peace sign is explicitly rejected.
    """

    # MediaPipe 21-landmark indices
    WRIST = 0
    INDEX_MCP, INDEX_PIP, INDEX_TIP = 5, 6, 8
    MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP = 9, 10, 12
    RING_MCP, RING_PIP, RING_TIP = 13, 14, 16
    PINKY_MCP, PINKY_PIP, PINKY_TIP = 17, 18, 20

    def __init__(
        self,
        model_path: str | Path,
        hold_seconds: float = 1.0,
        cooldown_seconds: float = 2.5,
        confidence_threshold: float = 0.70,
    ) -> None:
        self._model_path = Path(model_path)
        self._hold_seconds = hold_seconds
        self._cooldown_seconds = cooldown_seconds
        self._confidence_threshold = confidence_threshold

        self._landmarker: vision.HandLandmarker | None = None
        self._ready = False
        self._error: str | None = None

        self._hold_start: float | None = None
        self._last_trigger_time: float = 0.0

        self._initialize()

    def _initialize(self) -> None:
        if not self._model_path.exists():
            self._error = f"HandLandmarker model not found: {self._model_path}"
            logger.error(self._error)
            return
        try:
            options = vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(self._model_path)),
                running_mode=vision.RunningMode.IMAGE,
                num_hands=2,
                min_hand_detection_confidence=0.5,
                min_hand_presence_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            self._landmarker = vision.HandLandmarker.create_from_options(options)
            self._ready = True
            logger.info("RamGestureDetector initialized with %s", self._model_path.name)
        except Exception as exc:
            self._error = f"Failed to initialize RamGestureDetector: {exc}"
            logger.exception(self._error)

    @property
    def is_ready(self) -> bool:
        return self._ready and self._landmarker is not None

    @property
    def error(self) -> str | None:
        return self._error

    def reset(self) -> None:
        self._hold_start = None

    @staticmethod
    def _dist(a: Any, b: Any) -> float:
        return math.hypot(float(a.x) - float(b.x), float(a.y) - float(b.y))

    @classmethod
    def _finger_extension_ratio(cls, lm: Sequence[Any], pip_idx: int, tip_idx: int) -> float:
        """Ratio > 1.0 means finger tip is farther from wrist than PIP joint (extended)."""
        wrist = lm[cls.WRIST]
        pip_d = cls._dist(wrist, lm[pip_idx])
        tip_d = cls._dist(wrist, lm[tip_idx])
        return tip_d / max(pip_d, 1e-5)

    @classmethod
    def _palm_size(cls, lm: Sequence[Any]) -> float:
        return max(cls._dist(lm[cls.WRIST], lm[cls.MIDDLE_MCP]), 1e-4)

    @classmethod
    def _score_pair(cls, raised_lm: Sequence[Any], wrap_lm: Sequence[Any]) -> tuple[float, str]:
        """Score a candidate (raised_hand, wrapping_hand) pair in [0.0, 1.0]."""
        palm_a = cls._palm_size(raised_lm)
        palm_b = cls._palm_size(wrap_lm)
        avg_palm = 0.5 * (palm_a + palm_b)

        # 1. Raised hand: index & middle extended, ring & pinky folded
        idx_ext = cls._finger_extension_ratio(raised_lm, cls.INDEX_PIP, cls.INDEX_TIP)
        mid_ext = cls._finger_extension_ratio(raised_lm, cls.MIDDLE_PIP, cls.MIDDLE_TIP)
        rng_ext = cls._finger_extension_ratio(raised_lm, cls.RING_PIP, cls.RING_TIP)
        pnk_ext = cls._finger_extension_ratio(raised_lm, cls.PINKY_PIP, cls.PINKY_TIP)

        if idx_ext <= 1.15 or mid_ext <= 1.15:
            return 0.0, "Raise index and middle fingers"
        raised_score = 0.0
        if idx_ext > 1.15:
            raised_score += 0.25
        if mid_ext > 1.15:
            raised_score += 0.25
        if rng_ext < 1.08:
            raised_score += 0.15
        if pnk_ext < 1.08:
            raised_score += 0.15

        # Vertical / upward orientation of index & middle on raised hand (y decreases upward)
        upward_idx = raised_lm[cls.INDEX_TIP].y < raised_lm[cls.INDEX_MCP].y
        upward_mid = raised_lm[cls.MIDDLE_TIP].y < raised_lm[cls.MIDDLE_MCP].y
        if upward_idx and upward_mid:
            raised_score += 0.10

        # Index & middle held relatively together (Ram seal vs wide V peace sign)
        tip_gap = cls._dist(raised_lm[cls.INDEX_TIP], raised_lm[cls.MIDDLE_TIP]) / palm_a
        if tip_gap < 0.75:
            raised_score += 0.10

        # 2. Wrapping hand: at least 3 fingers folded/curled around the raised hand
        wrap_folded = sum(
            1
            for pip_i, tip_i in (
                (cls.INDEX_PIP, cls.INDEX_TIP),
                (cls.MIDDLE_PIP, cls.MIDDLE_TIP),
                (cls.RING_PIP, cls.RING_TIP),
                (cls.PINKY_PIP, cls.PINKY_TIP),
            )
            if cls._finger_extension_ratio(wrap_lm, pip_i, tip_i) < 1.12
        )
        wrap_score = min(1.0, wrap_folded / 3.0)

        # 3. Hand-to-hand proximity: wrapping hand overlaps/cradles raised fingers
        raised_mid_x = 0.5 * (raised_lm[cls.INDEX_PIP].x + raised_lm[cls.MIDDLE_PIP].x)
        raised_mid_y = 0.5 * (raised_lm[cls.INDEX_PIP].y + raised_lm[cls.MIDDLE_PIP].y)
        wrap_center_x = 0.5 * (wrap_lm[cls.INDEX_MCP].x + wrap_lm[cls.PINKY_MCP].x)
        wrap_center_y = 0.5 * (wrap_lm[cls.INDEX_MCP].y + wrap_lm[cls.PINKY_MCP].y)

        cradle_dist = math.hypot(raised_mid_x - wrap_center_x, raised_mid_y - wrap_center_y) / avg_palm
        wrist_dist = cls._dist(raised_lm[cls.WRIST], wrap_lm[cls.WRIST]) / avg_palm

        if cradle_dist < 1.35:
            proximity_score = 1.0
        elif cradle_dist < 2.1:
            proximity_score = max(0.0, 1.0 - (cradle_dist - 1.35) / 0.75)
        else:
            proximity_score = 0.0

        if wrist_dist > 3.5:
            proximity_score *= 0.4

        total = 0.45 * raised_score + 0.25 * wrap_score + 0.30 * proximity_score
        reason = "Ram seal matched" if total >= 0.70 else "Hands visible, forming seal"
        return float(np.clip(total, 0.0, 1.0)), reason

    @classmethod
    def evaluate_landmarks(
        cls, hands_landmarks: Sequence[Sequence[Any]]
    ) -> tuple[bool, float, str]:
        """Pure geometric evaluation of normalized hand landmarks (testable without camera)."""
        if len(hands_landmarks) == 0:
            return False, 0.0, "No hands detected"
        if len(hands_landmarks) == 1:
            return False, 0.15, "Only one hand visible; Ram seal requires both hands"

        s1, r1 = cls._score_pair(hands_landmarks[0], hands_landmarks[1])
        s2, r2 = cls._score_pair(hands_landmarks[1], hands_landmarks[0])
        best_score, best_reason = (s1, r1) if s1 >= s2 else (s2, r2)
        detected = best_score >= 0.70
        return detected, round(best_score, 3), best_reason

    def detect(self, frame_bgr: np.ndarray, now: float | None = None) -> GestureResult:
        """Run MediaPipe HandLandmarker on BGR frame and update gesture hold timer."""
        ts = time.monotonic() if now is None else now
        if not self.is_ready or self._landmarker is None:
            return GestureResult(
                detected=False,
                confidence=0.0,
                hold_progress=0.0,
                triggered=False,
                hands_visible=0,
                reason=self._error or "Detector not ready",
                landmarks_px=[],
            )

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect(mp_image)

        hands = result.hand_landmarks or []
        h, w = frame_bgr.shape[:2]
        landmarks_px = [
            [(int(pt.x * w), int(pt.y * h)) for pt in hand]
            for hand in hands
        ]

        detected, confidence, reason = self.evaluate_landmarks(hands)
        triggered = False
        hold_progress = 0.0

        in_cooldown = (ts - self._last_trigger_time) < self._cooldown_seconds
        if detected and not in_cooldown:
            if self._hold_start is None:
                self._hold_start = ts
            elapsed = ts - self._hold_start
            hold_progress = float(np.clip(elapsed / max(self._hold_seconds, 0.1), 0.0, 1.0))
            if elapsed >= self._hold_seconds:
                triggered = True
                self._last_trigger_time = ts
                self._hold_start = None
        else:
            self._hold_start = None
            if in_cooldown and detected:
                reason = "Cooldown active"

        return GestureResult(
            detected=detected,
            confidence=confidence,
            hold_progress=round(hold_progress, 3),
            triggered=triggered,
            hands_visible=len(hands),
            reason=reason,
            landmarks_px=landmarks_px,
        )

    def close(self) -> None:
        if self._landmarker is not None:
            try:
                self._landmarker.close()
            except Exception:
                pass
            self._landmarker = None
            self._ready = False
