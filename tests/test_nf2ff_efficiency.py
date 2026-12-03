"""Tests for per-frequency NF2FF efficiency masking."""

from __future__ import annotations

import numpy as np

from app.postproc.nf2ff import mask_implausible_efficiency


def test_masks_only_the_invalid_frequency_points():
    efficiency = [0.9, 1.06, 1.0, None]
    gain = np.ones((4, 2, 2))

    masked_eff, masked_gain, invalid = mask_implausible_efficiency(
        efficiency, gain
    )

    assert invalid == [1]
    assert masked_eff == [0.9, None, 1.0, None]
    assert np.isnan(masked_gain[1]).all()
    assert not np.isnan(masked_gain[0]).any()
    assert not np.isnan(masked_gain[2]).any()


def test_no_invalid_points_leave_everything_visible():
    efficiency = [0.8, 0.95, 1.0]
    gain = np.ones((3, 2, 2))

    masked_eff, masked_gain, invalid = mask_implausible_efficiency(
        efficiency, gain
    )

    assert invalid == []
    assert masked_eff == efficiency
    assert np.array_equal(masked_gain, gain)


def test_missing_gain_array_is_tolerated():
    masked_eff, masked_gain, invalid = mask_implausible_efficiency(
        [0.9, 1.2], None
    )
    assert invalid == [1]
    assert masked_eff == [0.9, None]
    assert masked_gain is None
