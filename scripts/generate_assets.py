"""Generates high-detail transparent PNG crow sprite sheets and feather assets."""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw


def _draw_crow_frame(size: int, flap_phase: float) -> Image.Image:
    """Render one anti-aliased flying crow frame at `size`x`size` RGBA."""
    ss = 4  # supersampling factor
    w = h = size * ss
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    cx, cy = w * 0.50, h * 0.52
    # Wing angle oscillates between upstroke (-1.0) and downstroke (+1.0)
    wing_lift = math.sin(flap_phase * 2.0 * math.pi)
    wing_spread = 0.85 + 0.15 * math.cos(flap_phase * 2.0 * math.pi)

    obsidian = (12, 13, 18, 255)
    charcoal = (26, 28, 36, 255)
    sheen = (52, 56, 72, 210)
    beak_color = (22, 22, 26, 255)
    eye_glint = (180, 38, 48, 220)

    # Tail feathers (fanned at rear-left, crow flies right/upward by default)
    tail_base = (cx - w * 0.14, cy + h * 0.03)
    for i, ang_deg in enumerate([-18, -8, 2, 12]):
        ang = math.radians(175 + ang_deg)
        t_len = w * (0.20 if i in (1, 2) else 0.17)
        tip = (tail_base[0] + math.cos(ang) * t_len, tail_base[1] + math.sin(ang) * t_len)
        perp = (-math.sin(ang) * w * 0.022, math.cos(ang) * w * 0.022)
        poly = [
            (tail_base[0] + perp[0] * 0.5, tail_base[1] + perp[1] * 0.5),
            (tip[0] + perp[0] * 0.9, tip[1] + perp[1] * 0.9),
            (tip[0] - perp[0] * 0.9, tip[1] - perp[1] * 0.9),
            (tail_base[0] - perp[0] * 0.5, tail_base[1] - perp[1] * 0.5),
        ]
        draw.polygon(poly, fill=obsidian)

    # Back wing (drawn behind body)
    def draw_wing(is_front: bool) -> None:
        shoulder_x = cx + (w * 0.02 if is_front else -w * 0.01)
        shoulder_y = cy - (h * 0.02 if is_front else h * 0.04)
        lift_y = -wing_lift * h * (0.28 if is_front else 0.24)
        span_x = w * (0.30 if is_front else 0.26) * wing_spread
        dir_x = -0.35 if is_front else -0.55

        elbow = (
            shoulder_x + span_x * dir_x * 0.55,
            shoulder_y + lift_y * 0.65 - h * 0.04,
        )
        wrist = (
            shoulder_x + span_x * dir_x * 0.95 - w * 0.06,
            shoulder_y + lift_y * 1.05,
        )
        trailing_inner = (shoulder_x - w * 0.13, shoulder_y + h * 0.05)
        trailing_mid = (
            (elbow[0] + trailing_inner[0]) * 0.5 - w * 0.04,
            (elbow[1] + trailing_inner[1]) * 0.5 + h * 0.06,
        )

        wing_poly = [
            (shoulder_x + w * 0.03, shoulder_y),
            elbow,
            wrist,
            (wrist[0] - w * 0.08, wrist[1] + h * 0.05 - wing_lift * h * 0.04),
            trailing_mid,
            trailing_inner,
        ]
        fill_col = obsidian if is_front else (8, 9, 13, 245)
        draw.polygon(wing_poly, fill=fill_col)

        # Primary feather tips fanned from wrist
        for p in range(4):
            frac = p / 3.0
            p_base = (
                wrist[0] * (1 - frac * 0.35) + trailing_mid[0] * (frac * 0.35),
                wrist[1] * (1 - frac * 0.35) + trailing_mid[1] * (frac * 0.35),
            )
            p_tip = (
                wrist[0] - w * (0.11 - p * 0.015),
                wrist[1] + h * (-0.03 + p * 0.035) - wing_lift * h * 0.05,
            )
            draw.line([p_base, p_tip], fill=fill_col, width=max(2, int(w * 0.018)))

        if is_front:
            # Subtle feather sheen along leading edge
            draw.line(
                [(shoulder_x, shoulder_y), elbow, wrist],
                fill=sheen,
                width=max(2, int(w * 0.012)),
            )

    draw_wing(is_front=False)

    # Torso (sleek aerodynamic ellipse)
    body_pts = [
        (cx - w * 0.16, cy + h * 0.02),
        (cx - w * 0.04, cy - h * 0.055),
        (cx + w * 0.12, cy - h * 0.045),
        (cx + w * 0.16, cy + h * 0.01),
        (cx + w * 0.06, cy + h * 0.065),
        (cx - w * 0.11, cy + h * 0.055),
    ]
    draw.polygon(body_pts, fill=charcoal)

    # Head & neck
    head_cx, head_cy = cx + w * 0.165, cy - h * 0.045
    hr = w * 0.058
    draw.ellipse(
        [head_cx - hr, head_cy - hr * 0.9, head_cx + hr, head_cy + hr * 0.9],
        fill=obsidian,
    )

    # Curved crow beak
    beak_pts = [
        (head_cx + hr * 0.72, head_cy - hr * 0.35),
        (head_cx + hr * 1.95, head_cy + hr * 0.08),
        (head_cx + hr * 0.72, head_cy + hr * 0.35),
    ]
    draw.polygon(beak_pts, fill=beak_color)

    # Subtle crimson Sharingan-inspired eye glint
    er = max(2, int(w * 0.009))
    ex, ey = head_cx + hr * 0.32, head_cy - hr * 0.15
    draw.ellipse([ex - er, ey - er, ex + er, ey + er], fill=eye_glint)

    # Front wing
    draw_wing(is_front=True)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def _draw_feather(size: int, variant: int) -> Image.Image:
    """Render a detailed black crow feather with central rachis and vane notch."""
    ss = 4
    w = h = size * ss
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    curve = (variant - 1) * w * 0.06
    pts_left = []
    pts_right = []
    steps = 18
    for i in range(steps + 1):
        t = i / steps
        y = h * 0.10 + t * h * 0.80
        x_center = w * 0.50 + math.sin(t * math.pi) * curve
        # Vane width profile
        width = math.sin(t * math.pi) * w * 0.16 * (1.0 - 0.2 * t)
        if i == 11 and variant != 1:
            width *= 0.55  # natural barb notch
        if t > 0.86:
            width *= 0.15  # quill calamus
        pts_left.append((x_center - width, y))
        pts_right.append((x_center + width * 0.78, y))

    poly = pts_left + list(reversed(pts_right))
    draw.polygon(poly, fill=(16, 17, 23, 240))

    # Central rachis (shaft)
    shaft_pts = [
        (w * 0.50 + math.sin((i / steps) * math.pi) * curve, h * 0.10 + (i / steps) * h * 0.82)
        for i in range(steps + 1)
    ]
    draw.line(shaft_pts, fill=(46, 49, 62, 230), width=max(2, int(w * 0.016)))

    return img.resize((size, size), Image.Resampling.LANCZOS)


def generate_all_assets(assets_root: Path) -> None:
    sprites_dir = assets_root / "crows" / "spritesheets"
    feathers_dir = assets_root / "feathers"
    models_dir = assets_root / "models"
    sprites_dir.mkdir(parents=True, exist_ok=True)
    feathers_dir.mkdir(parents=True, exist_ok=True)
    models_dir.mkdir(parents=True, exist_ok=True)

    # 6-frame horizontal crow sprite sheet (128x128 per frame -> 768x128)
    frame_size = 128
    num_frames = 6
    sheet = Image.new("RGBA", (frame_size * num_frames, frame_size), (0, 0, 0, 0))
    for idx in range(num_frames):
        frame = _draw_crow_frame(frame_size, idx / num_frames)
        sheet.paste(frame, (idx * frame_size, 0))
    sheet.save(sprites_dir / "crow_flap_sheet.png", "PNG")

    # 3 feather PNGs (64x64)
    for variant in range(3):
        feather = _draw_feather(64, variant)
        feather.save(feathers_dir / f"feather_{variant}.png", "PNG")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent / "assets"
    generate_all_assets(root)
    print(f"Generated crow spritesheet and feathers in {root}")
