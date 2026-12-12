"""Unit tests for the VTK viewer colour palettes (Qt-free)."""

from __future__ import annotations

import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))


def test_defaults_cover_the_documented_viewer_families():
    from app.viewer_colors import (
        DEFAULT_ANTENNA_VTK_COLORS,
        DEFAULT_DESIGN_COLORS,
        DEFAULT_FIELD_COLORS,
    )

    assert DEFAULT_FIELD_COLORS["background"] == "#26262e"
    assert DEFAULT_DESIGN_COLORS["selection"] == "#ffd100"
    assert DEFAULT_ANTENNA_VTK_COLORS["background_top"] == "#f7faff"
    assert all(
        value.startswith("#") and len(value) == 7
        for palettes in (
            DEFAULT_FIELD_COLORS,
            DEFAULT_DESIGN_COLORS,
            DEFAULT_ANTENNA_VTK_COLORS,
        )
        for value in palettes.values()
    )


def test_normalize_colors_keeps_valid_values_and_ignores_bad_ones():
    from app.viewer_colors import DEFAULT_FIELD_COLORS, normalize_colors

    merged = normalize_colors(
        {"background": "#ABCDEF", "geometry": "not-a-colour", "unknown": "#ffffff"},
        DEFAULT_FIELD_COLORS,
    )
    assert merged["background"] == "#abcdef"
    assert merged["geometry"] == DEFAULT_FIELD_COLORS["geometry"]
    assert "unknown" not in merged


def test_rgb01_converts_and_falls_back():
    from app.viewer_colors import rgb01

    assert rgb01("#ff8000", "#000000") == (1.0, 128 / 255.0, 0.0)
    assert rgb01("broken", "#000000") == (0.0, 0.0, 0.0)
