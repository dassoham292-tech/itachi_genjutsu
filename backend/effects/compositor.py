from __future__ import annotations

import cv2
import numpy as np


class BackgroundCompositor:
    """
    Preserves the clean background, removes the disappearing person without black holes,
    and composites animated crows and feathers cleanly over the scene.
    """

    def __init__(self) -> None:
        self._clean_bg: np.ndarray | None = None
        self._running_bg: np.ndarray | None = None
        self._bg_seen_mask: np.ndarray | None = None
        self._bg_is_clean: bool = False

    @property
    def has_clean_background(self) -> bool:
        return self._clean_bg is not None

    @property
    def is_clean_capture(self) -> bool:
        return self._bg_is_clean

    def reset(self) -> None:
        self._clean_bg = None
        self._bg_is_clean = False

    def update_background_estimate(self, frame_bgr: np.ndarray, person_mask: np.ndarray | None) -> None:
        """
        Continuously update a running background model using ONLY pixels confirmed
        outside the person mask, tracking which pixels have actually been observed.
        """
        h, w = frame_bgr.shape[:2]
        if self._running_bg is None or self._running_bg.shape != frame_bgr.shape:
            self._running_bg = frame_bgr.astype(np.float32)
            if person_mask is None:
                self._bg_seen_mask = np.ones((h, w), dtype=bool)
            else:
                self._bg_seen_mask = person_mask < 0.08
            return

        assert self._bg_seen_mask is not None
        if person_mask is None:
            cv2.accumulateWeighted(frame_bgr, self._running_bg, 0.05)
            self._bg_seen_mask[:] = True
            return

        # Exclude a generous margin around any foreground pixel so hair/shirt edges never pollute _running_bg
        fg_near = cv2.dilate((person_mask > 0.04).astype(np.uint8), np.ones((25, 25), np.uint8), iterations=1)
        bg_only = ((person_mask < 0.03) & (fg_near == 0)).astype(np.uint8)
        if np.any(bg_only):
            newly_seen = (bg_only > 0) & (~self._bg_seen_mask)
            if np.any(newly_seen):
                self._running_bg[newly_seen] = frame_bgr[newly_seen].astype(np.float32)
                self._bg_seen_mask[newly_seen] = True
            cv2.accumulateWeighted(frame_bgr, self._running_bg, 0.08, mask=bg_only)

    def capture_clean_background(
        self, frame_bgr: np.ndarray, person_mask: np.ndarray | None
    ) -> bool:
        """
        Capture background before transformation starts.
        Uses genuinely observed background pixels where available and inpaints any
        never-revealed foreground region with a wide safety margin so zero user traces remain.
        """
        if person_mask is None or float(np.mean(person_mask > 0.15)) < 0.02:
            self._clean_bg = frame_bgr.copy()
            self._bg_is_clean = True
            return True

        # Wide dilation (~45px) so inpaint borders sit cleanly on the background, never on hair/shoulders
        fg_binary = (person_mask > 0.03).astype(np.uint8)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (45, 45))
        fg_dilated = cv2.dilate(fg_binary, kernel, iterations=2)

        bg = frame_bgr.copy()
        inpaint_mask = fg_dilated.copy()

        if (
            self._running_bg is not None
            and self._running_bg.shape == frame_bgr.shape
            and self._bg_seen_mask is not None
        ):
            running_u8 = np.clip(self._running_bg, 0, 255).astype(np.uint8)
            use_running = (fg_dilated > 0) & self._bg_seen_mask
            if np.any(use_running):
                bg[use_running] = running_u8[use_running]
            inpaint_mask = ((fg_dilated > 0) & (~self._bg_seen_mask)).astype(np.uint8)

        if np.any(inpaint_mask):
            h, w = bg.shape[:2]
            scale = 0.25 if max(h, w) > 480 else 0.5
            sw, sh = max(16, int(w * scale)), max(16, int(h * scale))
            small_bg = cv2.resize(bg, (sw, sh), interpolation=cv2.INTER_AREA)
            small_mask = cv2.resize(inpaint_mask * 255, (sw, sh), interpolation=cv2.INTER_NEAREST)
            # Dilate mask at small scale so INTER_AREA-averaged hair/shirt edge pixels are excluded
            small_mask = cv2.dilate(small_mask, np.ones((7, 7), np.uint8), iterations=1)
            inpainted_small = cv2.inpaint(small_bg, small_mask, 21, cv2.INPAINT_NS)
            inpainted_small = cv2.GaussianBlur(inpainted_small, (9, 9), 3.0)
            inpainted = cv2.resize(inpainted_small, (w, h), interpolation=cv2.INTER_LINEAR)

            # Expand mask slightly to match small_mask dilation and feather smoothly without hard step
            expanded_mask = cv2.dilate(inpaint_mask, np.ones((29, 29), np.uint8), iterations=1)
            feather = cv2.GaussianBlur(expanded_mask.astype(np.float32), (51, 51), 15.0)[:, :, None]
            bg = np.clip(
                inpainted.astype(np.float32) * feather + bg.astype(np.float32) * (1.0 - feather),
                0,
                255,
            ).astype(np.uint8)

        self._clean_bg = bg
        self._bg_is_clean = False
        return False

    def composite(
        self,
        live_frame_bgr: np.ndarray,
        person_alpha: np.ndarray | None,
        disintegration_active: bool,
        completed: bool,
    ) -> np.ndarray:
        """
        Compose the base scene before drawing crows & feathers:
        - Normal mode: live webcam frame.
        - Disintegration active: smooth alpha blend of live person over preserved background.
        - Completed: preserved clean background with person completely gone.
        """
        if completed and self._clean_bg is not None:
            return self._clean_bg.copy()

        if disintegration_active and self._clean_bg is not None and person_alpha is not None:
            alpha_3 = np.repeat(np.clip(person_alpha, 0.0, 1.0)[:, :, None], 3, axis=2)
            fg = live_frame_bgr.astype(np.float32)
            bg = self._clean_bg.astype(np.float32)
            blended = fg * alpha_3 + bg * (1.0 - alpha_3)
            return np.clip(blended, 0, 255).astype(np.uint8)

        return live_frame_bgr.copy()
