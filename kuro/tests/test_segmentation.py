import numpy as np
import pytest

from backend.config import config
from backend.vision.segmentation import PersonSegmenter


@pytest.fixture(scope="module")
def segmenter():
    seg = PersonSegmenter(config.selfie_segmenter_model, temporal_alpha=0.5)
    yield seg
    seg.close()


def test_segmenter_initializes_and_outputs_valid_mask(segmenter: PersonSegmenter) -> None:
    assert segmenter.is_ready is True

    blank = np.zeros((240, 320, 3), dtype=np.uint8)
    mask = segmenter.segment(blank)
    assert mask is not None
    assert mask.shape == (240, 320)
    assert mask.dtype == np.float32
    assert float(mask.min()) >= 0.0
    assert float(mask.max()) <= 1.0


def test_temporal_mask_smoothing_reduces_step_jump(segmenter: PersonSegmenter) -> None:
    segmenter.reset_temporal_state()
    m1 = np.zeros((64, 64), dtype=np.float32)
    m2 = np.ones((64, 64), dtype=np.float32)

    out1 = segmenter.smooth_mask(m1)
    out2 = segmenter.smooth_mask(m2)
    assert float(out1.mean()) < 0.05
    assert 0.3 < float(out2.mean()) < 0.85
