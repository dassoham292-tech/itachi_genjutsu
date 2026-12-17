import numpy as np

from backend.config import CROWS_SPRITES_DIR, FEATHERS_DIR
from backend.core.effect_controller import DisintegrationController
from backend.core.state_manager import AppState, EffectSettings, StateManager
from backend.effects.compositor import BackgroundCompositor
from backend.effects.crow_engine import CrowEngine
from backend.effects.crow_sprite import CrowAssetLibrary
from backend.effects.disintegration import DisintegrationEngine
from backend.effects.feather_engine import FeatherEngine


def test_disintegration_lifecycle_and_reactivation_guard() -> None:
    state_mgr = StateManager()
    state_mgr.set_state(AppState.DETECTING_GESTURE)
    state_mgr.update_settings(EffectSettings(disintegration_duration=1.5))

    assets = CrowAssetLibrary(CROWS_SPRITES_DIR, FEATHERS_DIR)
    controller = DisintegrationController(
        state_manager=state_mgr,
        crow_engine=CrowEngine(assets),
        feather_engine=FeatherEngine(assets),
        disintegration_engine=DisintegrationEngine(),
        compositor=BackgroundCompositor(),
    )

    frame = np.full((240, 320, 3), 180, dtype=np.uint8)
    mask = np.zeros((240, 320), dtype=np.float32)
    mask[30:220, 100:220] = 1.0

    t = 100.0
    assert controller.trigger(frame, mask, now=t) is True
    assert state_mgr.state == AppState.TRANSFORMATION_STARTED
    # Accidental reactivation blocked
    assert controller.trigger(frame, mask, now=t + 0.1) is False

    # Advance past activation phase (0.35s)
    controller.process_frame(frame, mask, now=t + 0.4)
    assert state_mgr.state == AppState.CROW_DISINTEGRATION

    # Advance past disintegration duration (1.5s)
    controller.process_frame(frame, mask, now=t + 2.1)
    assert state_mgr.state in (AppState.FLOCK_DEPARTURE, AppState.COMPLETED)

    # Reset restores gesture detection
    controller.reset()
    assert state_mgr.state == AppState.DETECTING_GESTURE
    assert controller.can_trigger() is True


def test_compositor_removes_stationary_person_with_zero_traces() -> None:
    comp = BackgroundCompositor()
    # Uniform bright wall background (200, 200, 200) with a dark red person (20, 20, 220) in center
    frame = np.full((120, 160, 3), 200, dtype=np.uint8)
    frame[20:110, 50:110] = (20, 20, 220)
    mask = np.zeros((120, 160), dtype=np.float32)
    mask[20:110, 50:110] = 1.0

    # User is present from frame 1
    comp.update_background_estimate(frame, mask)
    comp.update_background_estimate(frame, mask)
    comp.capture_clean_background(frame, mask)

    out = comp.composite(frame, person_alpha=None, disintegration_active=False, completed=True)
    # Center where person stood must now match surrounding wall (~200), not red (20, 20, 220)
    center_pixel = out[65, 80]
    assert int(center_pixel[0]) > 180
    assert int(center_pixel[1]) > 180
    assert int(center_pixel[2]) > 180
