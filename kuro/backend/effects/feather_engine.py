from __future__ import annotations

from dataclasses import dataclass
import math
import random
import numpy as np

from backend.core.state_manager import EffectSettings
from backend.effects.crow_sprite import CrowAssetLibrary, blend_bgra_onto_bgr


@dataclass
class FeatherParticle:
    x: float
    y: float
    vx: float
    vy: float
    angle: float
    spin: float
    scale: float
    lifetime: float
    max_lifetime: float
    opacity: float
    flutter_phase: float
    sprite_idx: int


class FeatherEngine:
    """Secondary effect: loose black feathers drifting and rotating from the disappearing body."""

    def __init__(self, assets: CrowAssetLibrary, max_feathers: int = 120) -> None:
        self._assets = assets
        self._max_feathers = max_feathers
        self._feathers: list[FeatherParticle] = []
        self._rng = random.Random()

    @property
    def active_count(self) -> int:
        return len(self._feathers)

    def clear(self) -> None:
        self._feathers.clear()

    def spawn_from_points(
        self,
        points_xy: np.ndarray,
        count: int,
        settings: EffectSettings,
    ) -> int:
        if (
            len(points_xy) == 0
            or count <= 0
            or not self._assets.feather_sprites
            or settings.feather_density <= 0.01
        ):
            return 0

        available = max(0, self._max_feathers - len(self._feathers))
        to_spawn = min(count, available)
        if to_spawn <= 0:
            return 0

        indices = np.random.randint(0, len(points_xy), size=to_spawn)
        num_sprites = len(self._assets.feather_sprites)

        spawned = 0
        for idx in indices:
            px, py = float(points_xy[idx, 0]), float(points_xy[idx, 1])
            self._feathers.append(
                FeatherParticle(
                    x=px + self._rng.uniform(-10.0, 10.0),
                    y=py + self._rng.uniform(-10.0, 10.0),
                    vx=self._rng.uniform(-55.0, 55.0) * settings.flight_dispersion,
                    vy=self._rng.uniform(-45.0, 35.0),
                    angle=self._rng.uniform(0.0, 360.0),
                    spin=self._rng.uniform(-140.0, 140.0),
                    scale=self._rng.uniform(0.28, 0.58),
                    lifetime=0.0,
                    max_lifetime=self._rng.uniform(1.8, 3.6),
                    opacity=0.95,
                    flutter_phase=self._rng.uniform(0.0, math.tau),
                    sprite_idx=self._rng.randrange(num_sprites),
                )
            )
            spawned += 1
        return spawned

    def update(self, dt: float, frame_width: int, frame_height: int) -> None:
        if not self._feathers or dt <= 0:
            return

        dt = min(dt, 0.1)
        alive: list[FeatherParticle] = []
        for f in self._feathers:
            f.lifetime += dt
            if f.lifetime >= f.max_lifetime:
                continue

            f.flutter_phase += 3.5 * dt
            # Air drag + gentle downward gravity + lateral flutter
            f.vx *= max(0.0, 1.0 - 0.8 * dt)
            f.vy += 32.0 * dt
            f.x += (f.vx + math.sin(f.flutter_phase) * 28.0) * dt
            f.y += f.vy * dt
            f.angle = (f.angle + f.spin * dt) % 360.0

            progress = f.lifetime / f.max_lifetime
            f.opacity = max(0.0, 1.0 - progress ** 1.6)

            if -80 <= f.x <= frame_width + 80 and -80 <= f.y <= frame_height + 80:
                alive.append(f)

        self._feathers = alive

    def render(self, canvas_bgr: np.ndarray) -> None:
        if not self._feathers or not self._assets.feather_sprites:
            return
        sprites = self._assets.feather_sprites
        for f in self._feathers:
            blend_bgra_onto_bgr(
                canvas_bgr=canvas_bgr,
                sprite_bgra=sprites[f.sprite_idx],
                cx=f.x,
                cy=f.y,
                scale=f.scale,
                angle_deg=f.angle,
                opacity=f.opacity,
            )
