from dataclasses import dataclass

from backend.vision.ram_gesture_detector import RamGestureDetector


@dataclass
class Pt:
    x: float
    y: float


def _make_hand(
    wrist: tuple[float, float],
    extended: tuple[bool, bool, bool, bool],
    spread: float = 0.03,
) -> list[Pt]:
    """Build a synthetic 21-landmark hand for deterministic Ram seal geometry tests."""
    wx, wy = wrist
    pts = [Pt(wx, wy) for _ in range(21)]
    # Thumb (1..4)
    pts[1] = Pt(wx - 0.03, wy - 0.02)
    pts[2] = Pt(wx - 0.05, wy - 0.04)
    pts[3] = Pt(wx - 0.06, wy - 0.06)
    pts[4] = Pt(wx - 0.07, wy - 0.08)

    # Fingers: index (5..8), middle (9..12), ring (13..16), pinky (17..20)
    bases = [
        (5, -0.03, extended[0]),
        (9, 0.00, extended[1]),
        (13, 0.03, extended[2]),
        (17, 0.06, extended[3]),
    ]
    for mcp_idx, dx, is_ext in bases:
        mx, my = wx + dx, wy - 0.08
        pts[mcp_idx] = Pt(mx, my)
        pts[mcp_idx + 1] = Pt(mx, my - 0.04)  # PIP
        if is_ext:
            pts[mcp_idx + 2] = Pt(mx + dx * spread * 10, my - 0.07)
            pts[mcp_idx + 3] = Pt(mx + dx * spread * 15, my - 0.11)  # TIP extended up
        else:
            pts[mcp_idx + 2] = Pt(mx, my - 0.02)
            pts[mcp_idx + 3] = Pt(mx, my + 0.01)  # TIP folded toward palm
    return pts


def test_single_hand_peace_sign_rejected() -> None:
    peace_hand = _make_hand((0.5, 0.7), (True, True, False, False), spread=0.06)
    detected, confidence, reason = RamGestureDetector.evaluate_landmarks([peace_hand])
    assert detected is False
    assert confidence < 0.3
    assert "both hands" in reason.lower()


def test_two_hands_ram_seal_detected() -> None:
    raised = _make_hand((0.50, 0.72), (True, True, False, False), spread=0.005)
    wrapper = _make_hand((0.52, 0.64), (False, False, False, False), spread=0.01)
    detected, confidence, _ = RamGestureDetector.evaluate_landmarks([raised, wrapper])
    assert detected is True
    assert confidence >= 0.70


def test_two_distant_open_hands_rejected() -> None:
    hand_a = _make_hand((0.20, 0.70), (True, True, True, True))
    hand_b = _make_hand((0.80, 0.70), (True, True, True, True))
    detected, confidence, _ = RamGestureDetector.evaluate_landmarks([hand_a, hand_b])
    assert detected is False
    assert confidence < 0.70
    
def test_two_fists_rejected() -> None:
    a = _make_hand((0.50, 0.72), (False,) * 4)
    b = _make_hand((0.52, 0.64), (False,) * 4)
    detected, confidence, _ = RamGestureDetector.evaluate_landmarks([a, b])
    assert detected is False
