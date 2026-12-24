from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from az_worker import _image_batch_progress  # noqa: E402


def test_image_batch_progress_is_overall_batch_percentage():
    assert _image_batch_progress(0, 0, 4) == 0.0
    assert _image_batch_progress(0, 50, 4) == 12.5
    assert _image_batch_progress(1, 0, 4) == 25.0
    assert _image_batch_progress(3, 100, 4) == 100.0


def test_image_batch_progress_never_exceeds_one_hundred_or_drops_below_zero():
    assert _image_batch_progress(100, 100, 4) == 100.0
    assert _image_batch_progress(-100, -500, 4) == 0.0
    assert _image_batch_progress(2, 900, 4) == 75.0


def test_image_batch_progress_handles_non_finite_or_invalid_frame_values():
    assert _image_batch_progress(1, math.nan, 4) == 25.0
    assert _image_batch_progress(1, math.inf, 4) == 25.0
    assert _image_batch_progress(1, "not-a-number", 4) == 25.0


def test_image_batch_progress_uses_a_nonzero_total():
    assert _image_batch_progress(0, 100, 0) == 100.0
