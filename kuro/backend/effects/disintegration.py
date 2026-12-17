from __future__ import annotations

import cv2
import numpy as np


class DisintegrationEngine:
    """
    Computes a progressive, organic body-dissolution alpha mask and identifies
    newly dissolved body coordinates for crow and feather spawning.
    """

    def __init__(self) -> None:
        self._dissolve_field: np.ndarray | None = None
        self._prev_alpha: np.ndarray | None = None
        self._frozen_person_mask: np.ndarray | None = None

    def reset(self) -> None:
        self._dissolve_field = None
        self._prev_alpha = None
        self._frozen_person_mask = None

    def prepare(self, person_mask: np.ndarray) -> None:
        """Build a smooth, top-to-bottom + edge-weighted organic dissolution field."""
        h, w = person_mask.shape[:2]
        self._frozen_person_mask = np.clip(person_mask.astype(np.float32), 0.0, 1.0)
        self._prev_alpha = self._frozen_person_mask.copy()

        # Low-frequency organic noise upsampled for smooth wisp-like patches
        low_h, low_w = max(8, h // 24), max(8, w // 24)
        mid_h, mid_w = max(16, h // 8), max(16, w // 8)
        noise_low = cv2.resize(
            np.random.rand(low_h, low_w).astype(np.float32),
            (w, h),
            interpolation=cv2.INTER_CUBIC,
        )
        noise_mid = cv2.resize(
            np.random.rand(mid_h, mid_w).astype(np.float32),
            (w, h),
            interpolation=cv2.INTER_LINEAR,
        )
        noise = 0.65 * noise_low + 0.35 * noise_mid

        # Vertical gradient: head/shoulders (top) have lower threshold -> dissolve first
        ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        vertical_bias = np.broadcast_to(ys, (h, w))

        # Edge bias: outer silhouette dissolves slightly earlier than inner core
        binary = (self._frozen_person_mask > 0.35).astype(np.uint8)
        dist = cv2.distanceTransform(binary, cv2.DIST_L2, 5)
        max_dist = max(float(dist.max()), 1.0)
        core_bias = np.clip(dist / max_dist, 0.0, 1.0)

        field = 0.42 * vertical_bias + 0.28 * core_bias + 0.30 * noise
        # Normalize to [0.02, 0.92] so everything dissolves cleanly before progress=1.0
        f_min, f_max = float(field.min()), float(field.max())
        if f_max > f_min:
            field = (field - f_min) / (f_max - f_min)
        self._dissolve_field = 0.02 + 0.88 * field

    def step(
        self,
        live_mask: np.ndarray | None,
        progress: float,
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        Advance disintegration to `progress` in [0.0, 1.0].
        Returns:
            remaining_alpha: float32 [H, W] mask of the person still visible.
            spawn_points_xy: int32 [N, 2] array of (x, y) coordinates where body just dissolved.
        """
        if self._dissolve_field is None or self._frozen_person_mask is None:
            if live_mask is None:
                raise RuntimeError("DisintegrationEngine.step called before prepare()")
            self.prepare(live_mask)

        assert self._dissolve_field is not None
        assert self._frozen_person_mask is not None

        # Blend live mask slightly only in very early phase (< 0.15) to avoid sudden jump,
        # then lock to frozen silhouette so the disappearing person never pops back in.
        base_mask = self._frozen_person_mask
        if live_mask is not None and progress < 0.15:
            w_live = 0.25 * (1.0 - progress / 0.15)
            base_mask = np.maximum(base_mask * (1.0 - w_live) + live_mask * w_live, 0.0)

        band = 0.10
        # Soft step: 1.0 where field > progress, 0.0 where field < progress - band
        t = np.clip((self._dissolve_field - (progress - band)) / band, 0.0, 1.0)
        # Smoothstep
        dissolve_keep = t * t * (3.0 - 2.0 * t)
        remaining_alpha = np.clip(base_mask * dissolve_keep, 0.0, 1.0)
        if progress >= 0.98:
            remaining_alpha[:] = 0.0

        if self._prev_alpha is not None:
            delta = self._prev_alpha - remaining_alpha
            # Sample pixels that meaningfully dissolved this tick
            ys, xs = np.where((delta > 0.06) & (self._prev_alpha > 0.25))
            if len(xs) > 0:
                spawn_points_xy = np.column_stack((xs, ys))
            else:
                spawn_points_xy = np.empty((0, 2), dtype=np.int32)
        else:
            spawn_points_xy = np.empty((0, 2), dtype=np.int32)

        self._prev_alpha = remaining_alpha
        return remaining_alpha, spawn_points_xy
