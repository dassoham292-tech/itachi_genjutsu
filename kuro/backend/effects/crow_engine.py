from __future__ import annotations

from dataclasses import dataclass
import math
import random
import numpy as np

from backend.core.state_manager import EffectSettings
from backend.effects.crow_sprite import CrowAssetLibrary, blend_bgra_onto_bgr


@dataclass
class CrowAgent:
    x: float
    y: float
    vx: float
    vy: float
    ax: float
    ay: float
    scale: float
    rotation: float
    anim_frame: float
    anim_speed: float
    lifetime: float
    max_lifetime: float
    opacity: float
    turn_phase: float
    turn_freq: float
    flip_x: bool


class CrowEngine:
    """Simulates a flock of animated black crows emerging from a silhouette and flying away."""

    def __init__(self, assets: CrowAssetLibrary, max_crows: int = 140) -> None:
        self._assets = assets
        self._max_crows = max_crows
        self._crows: list[CrowAgent] = []
        self._rng = random.Random()

    @property
    def active_count(self) -> int:
        return len(self._crows)

    def clear(self) -> None:
        self._crows.clear()

    def spawn_from_points(
        self,
        points_xy: np.ndarray,
        count: int,
        settings: EffectSettings,
        frame_width: int,
        frame_height: int,
    ) -> int:
        """Spawn up to `count` crows distributed across `points_xy` (Nx2 array)."""
        if len(points_xy) == 0 or count <= 0 or not self._assets.is_ready:
            return 0

        available = max(0, self._max_crows - len(self._crows))
        to_spawn = min(count, available)
        if to_spawn <= 0:
            return 0

        indices = np.random.randint(0, len(points_xy), size=to_spawn)
        center_x = frame_width * 0.5
        speed_mul = settings.crow_flight_speed
        disp_mul = settings.flight_dispersion

        spawned = 0
        for idx in indices:
            px, py = float(points_xy[idx, 0]), float(points_xy[idx, 1])
            # Outward & upward bias relative to body horizontal center
            outward_dir = 1.0 if px >= center_x else -1.0
            if abs(px - center_x) < frame_width * 0.06:
                outward_dir = self._rng.choice([-1.0, 1.0])

            vx = outward_dir * self._rng.uniform(75.0, 230.0) * disp_mul * speed_mul
            vx += self._rng.uniform(-45.0, 45.0) * disp_mul
            vy = -self._rng.uniform(110.0, 290.0) * speed_mul

            # Depth-like scaling: some crows close (0.7-1.05), some far (0.28-0.55)
            depth_roll = self._rng.random()
            if depth_roll < 0.25:
                scale = self._rng.uniform(0.72, 1.08)
            elif depth_roll < 0.70:
                scale = self._rng.uniform(0.45, 0.70)
            else:
                scale = self._rng.uniform(0.28, 0.44)

            # Closer crows appear to move faster
            parallax = 0.7 + 0.5 * scale
            vx *= parallax
            vy *= parallax

            crow = CrowAgent(
                x=px + self._rng.uniform(-8.0, 8.0),
                y=py + self._rng.uniform(-8.0, 8.0),
                vx=vx,
                vy=vy,
                ax=outward_dir * self._rng.uniform(18.0, 60.0) * disp_mul,
                ay=-self._rng.uniform(35.0, 95.0) * speed_mul,
                scale=scale,
                rotation=self._rng.uniform(-16.0, 16.0),
                anim_frame=self._rng.uniform(0.0, float(len(self._assets.crow_frames))),
                anim_speed=self._rng.uniform(9.0, 15.0) * settings.wing_animation_speed,
                lifetime=0.0,
                max_lifetime=self._rng.uniform(2.2, 4.0),
                opacity=0.0,
                turn_phase=self._rng.uniform(0.0, math.tau),
                turn_freq=self._rng.uniform(1.5, 3.8),
                flip_x=vx < 0,
            )
            self._crows.append(crow)
            spawned += 1

        return spawned

    def update(
        self,
        dt: float,
        frame_width: int,
        frame_height: int,
        settings: EffectSettings,
    ) -> None:
        if not self._crows or dt <= 0:
            return

        dt = min(dt, 0.1)
        num_frames = max(1, len(self._assets.crow_frames))
        intensity = settings.flock_intensity
        margin = 160.0

        alive: list[CrowAgent] = []
        for c in self._crows:
            c.lifetime += dt
            if c.lifetime >= c.max_lifetime:
                continue

            # Curved flock turbulence + occasional direction shifts
            c.turn_phase += c.turn_freq * dt
            swirl_x = math.sin(c.turn_phase) * 75.0 * intensity
            swirl_y = math.cos(c.turn_phase * 0.7) * 45.0 * intensity

            c.vx += (c.ax + swirl_x) * dt
            c.vy += (c.ay + swirl_y) * dt
            c.x += c.vx * dt
            c.y += c.vy * dt

            # Keep sprite facing flight direction
            c.flip_x = c.vx < 0
            # Pitch angle along velocity vector
            speed_h = abs(c.vx) + 1e-3
            target_rot = math.degrees(math.atan2(-c.vy, speed_h)) * 0.45
            target_rot = max(-35.0, min(35.0, target_rot))
            c.rotation = target_rot if not c.flip_x else -target_rot

            # Wing flap animation
            c.anim_frame = (c.anim_frame + c.anim_speed * settings.wing_animation_speed * dt) % num_frames

            # Smooth fade-in on emergence, fade-out near end of life
            if c.lifetime < 0.18:
                c.opacity = c.lifetime / 0.18
            elif c.lifetime > c.max_lifetime - 0.5:
                c.opacity = max(0.0, (c.max_lifetime - c.lifetime) / 0.5)
            else:
                c.opacity = 1.0

            # Cull crows that have flown well outside the frame
            if (
                c.x < -margin
                or c.x > frame_width + margin
                or c.y < -margin
                or c.y > frame_height + margin
            ):
                continue

            alive.append(c)

        self._crows = alive

    def render(self, canvas_bgr: np.ndarray) -> None:
        if not self._crows or not self._assets.is_ready:
            return

        # Sort back-to-front by scale so smaller distant crows render behind closer ones
        frames = self._assets.crow_frames
        for c in sorted(self._crows, key=lambda item: item.scale):
            sprite = frames[int(c.anim_frame) % len(frames)]
            blend_bgra_onto_bgr(
                canvas_bgr=canvas_bgr,
                sprite_bgra=sprite,
                cx=c.x,
                cy=c.y,
                scale=c.scale,
                angle_deg=c.rotation,
                opacity=c.opacity,
                flip_x=c.flip_x,
            )
