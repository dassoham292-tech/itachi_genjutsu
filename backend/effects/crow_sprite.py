from __future__ import annotations

from pathlib import Path
import cv2
import numpy as np

from backend.utils.logging import logger


def blend_bgra_onto_bgr(
    canvas_bgr: np.ndarray,
    sprite_bgra: np.ndarray,
    cx: float,
    cy: float,
    scale: float,
    angle_deg: float,
    opacity: float,
    flip_x: bool = False,
) -> None:
    """Alpha-blend a BGRA sprite centered at (cx, cy) onto `canvas_bgr` in-place."""
    if opacity <= 0.01 or scale <= 0.02:
        return

    src = sprite_bgra
    if flip_x:
        src = cv2.flip(src, 1)

    sh, sw = src.shape[:2]
    target_w = max(4, int(sw * scale))
    target_h = max(4, int(sh * scale))

    if abs(angle_deg) > 1.0:
        center = (sw * 0.5, sh * 0.5)
        rot_mat = cv2.getRotationMatrix2D(center, angle_deg, scale)
        # Compute bounding box to avoid clipping rotated wingtips
        cos_a = abs(rot_mat[0, 0])
        sin_a = abs(rot_mat[0, 1])
        bound_w = max(4, int(sh * sin_a + sw * cos_a))
        bound_h = max(4, int(sh * cos_a + sw * sin_a))
        rot_mat[0, 2] += (bound_w * 0.5) - center[0]
        rot_mat[1, 2] += (bound_h * 0.5) - center[1]
        transformed = cv2.warpAffine(
            src,
            rot_mat,
            (bound_w, bound_h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0),
        )
    else:
        transformed = cv2.resize(src, (target_w, target_h), interpolation=cv2.INTER_LINEAR)

    th, tw = transformed.shape[:2]
    x1 = int(cx - tw * 0.5)
    y1 = int(cy - th * 0.5)
    x2 = x1 + tw
    y2 = y1 + th

    ch, cw = canvas_bgr.shape[:2]
    if x2 <= 0 or y2 <= 0 or x1 >= cw or y1 >= ch:
        return

    # Clip to canvas bounds
    sx1 = max(0, -x1)
    sy1 = max(0, -y1)
    sx2 = tw - max(0, x2 - cw)
    sy2 = th - max(0, y2 - ch)

    dx1 = max(0, x1)
    dy1 = max(0, y1)
    dx2 = min(cw, x2)
    dy2 = min(ch, y2)

    if dx2 <= dx1 or dy2 <= dy1:
        return

    patch = transformed[sy1:sy2, sx1:sx2]
    alpha = (patch[:, :, 3:4].astype(np.float32) / 255.0) * float(np.clip(opacity, 0.0, 1.0))
    roi = canvas_bgr[dy1:dy2, dx1:dx2].astype(np.float32)
    fg = patch[:, :, :3].astype(np.float32)

    blended = fg * alpha + roi * (1.0 - alpha)
    canvas_bgr[dy1:dy2, dx1:dx2] = blended.astype(np.uint8)


class CrowAssetLibrary:
    """Loads crow animation frames and feather PNG sprites into memory."""

    def __init__(self, sprites_dir: Path, feathers_dir: Path) -> None:
        self.crow_frames: list[np.ndarray] = []
        self.feather_sprites: list[np.ndarray] = []
        self.error: str | None = None
        self._load(sprites_dir, feathers_dir)

    def _load(self, sprites_dir: Path, feathers_dir: Path) -> None:
        sheet_path = sprites_dir / "crow_flap_sheet.png"
        if not sheet_path.exists():
            self.error = f"Crow spritesheet missing: {sheet_path}"
            logger.error(self.error)
            return

        sheet = cv2.imread(str(sheet_path), cv2.IMREAD_UNCHANGED)
        if sheet is None or sheet.ndim != 3 or sheet.shape[2] != 4:
            self.error = f"Invalid RGBA crow spritesheet: {sheet_path}"
            logger.error(self.error)
            return

        frame_h, total_w = sheet.shape[:2]
        num_frames = max(1, total_w // frame_h)
        for i in range(num_frames):
            frame = sheet[:, i * frame_h : (i + 1) * frame_h].copy()
            self.crow_frames.append(frame)

        if feathers_dir.exists():
            for p in sorted(feathers_dir.glob("*.png")):
                img = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
                if img is not None and img.ndim == 3 and img.shape[2] == 4:
                    self.feather_sprites.append(img)

        logger.info(
            "Loaded %d crow frames and %d feather sprites",
            len(self.crow_frames),
            len(self.feather_sprites),
        )

    @property
    def is_ready(self) -> bool:
        return len(self.crow_frames) > 0
