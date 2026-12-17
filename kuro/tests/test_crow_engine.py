import numpy as np

from backend.config import CROWS_SPRITES_DIR, FEATHERS_DIR
from backend.core.state_manager import EffectSettings
from backend.effects.crow_engine import CrowEngine
from backend.effects.crow_sprite import CrowAssetLibrary
from backend.effects.feather_engine import FeatherEngine


def test_crow_and_feather_engines_spawn_animate_and_render() -> None:
    assets = CrowAssetLibrary(CROWS_SPRITES_DIR, FEATHERS_DIR)
    assert assets.is_ready is True
    assert len(assets.crow_frames) == 6
    assert len(assets.feather_sprites) == 3

    crows = CrowEngine(assets, max_crows=50)
    feathers = FeatherEngine(assets, max_feathers=50)
    settings = EffectSettings()

    points = np.array([[320, 180], [340, 220], [300, 260], [360, 300]], dtype=np.int32)
    spawned_c = crows.spawn_from_points(points, 12, settings, 640, 480)
    spawned_f = feathers.spawn_from_points(points, 10, settings)
    assert spawned_c == 12
    assert spawned_f == 10

    crows.update(0.05, 640, 480, settings)
    feathers.update(0.05, 640, 480)

    canvas = np.full((480, 640, 3), 240, dtype=np.uint8)
    crows.render(canvas)
    feathers.render(canvas)
    # Dark crows & feathers must darken pixels on the bright canvas
    assert int(canvas.min()) < 100
