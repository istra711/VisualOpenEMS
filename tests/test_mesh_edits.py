"""Tests for the GUI <-> P0 mesh-edit exchange (pure functions)."""

from __future__ import annotations

import json

import pytest

from app.meshing.mesh_edits import (
    FORMAT_NAME,
    edits_payload,
    export_edits_json,
    merge_edits,
    parse_edits,
    read_edits_json,
)


def test_payload_converts_to_mm_and_sorts():
    payload = edits_payload(
        {"x": [0.2, 0.1, 0.1], "y": []},
        {"z": [0.05]},
        unit="cm",
    )
    assert payload["format"] == FORMAT_NAME
    assert payload["version"] == 1
    assert payload["unit"] == "mm"
    assert payload["source_unit"] == "cm"
    axes = {entry["name"]: entry for entry in payload["axes"]}
    assert axes["x"]["add"] == pytest.approx([1.0, 2.0])
    assert axes["z"]["remove"] == pytest.approx([0.5])


def test_parse_roundtrip_and_extra_metadata():
    payload = edits_payload({"x": [1.0]}, {"y": [2.0]}, unit="mm")
    payload["gaps"] = [{"axis": "x", "lo": 0.0, "hi": 1.0}]
    parsed = parse_edits(payload)
    assert parsed["add"]["x"] == [1.0]
    assert parsed["remove"]["y"] == [2.0]
    assert parsed["add"]["z"] == []


def test_parse_accepts_mapping_axes_and_other_units():
    parsed = parse_edits(
        {
            "format": FORMAT_NAME,
            "version": 1,
            "unit": "um",
            "axes": {"x": {"add": [1000.0], "remove": []}},
        }
    )
    assert parsed["add"]["x"] == pytest.approx([1.0])


def test_parse_rejects_wrong_format_version_and_coord_system():
    base = {
        "format": FORMAT_NAME,
        "version": 1,
        "unit": "mm",
        "axes": [{"name": "x", "add": [], "remove": []}],
    }
    with pytest.raises(ValueError, match=FORMAT_NAME):
        parse_edits({**base, "format": "other"})
    with pytest.raises(ValueError, match="Version"):
        parse_edits({**base, "version": 2})
    with pytest.raises(ValueError, match="kartesisch"):
        parse_edits({**base, "coord_system": "cylindrical"})


def test_merge_add_remove_and_duplicate():
    add = {"x": [1.0], "y": [], "z": []}
    remove = {"x": [], "y": [3.0], "z": []}
    parsed = {
        "add": {"x": [1.0, 1.5], "y": [3.0], "z": []},
        "remove": {"x": [], "y": [], "z": []},
    }
    stats = merge_edits(add, remove, parsed, unit="mm")
    assert add["x"] == pytest.approx([1.0, 1.5])
    # importing an add at 3.0 restores the stored removal instead of adding it
    assert remove["y"] == []
    assert add["y"] == []
    assert stats["added"] == 1
    assert stats["restored"] == 1
    assert stats["duplicates"] == 1


def test_merge_remove_drops_manual_add():
    add = {"x": [1.25], "y": [], "z": []}
    remove = {"x": [], "y": [], "z": []}
    parsed = {
        "add": {"x": [], "y": [], "z": []},
        "remove": {"x": [1.25], "y": [], "z": []},
    }
    stats = merge_edits(add, remove, parsed, unit="mm")
    assert add["x"] == []
    assert remove["x"] == []
    assert stats["dropped_adds"] == 1


def test_merge_handles_none_axis_values():
    add = {"x": None}
    remove = {}
    parsed = {
        "add": {"x": [1.0], "y": [], "z": []},
        "remove": {"x": [], "y": [], "z": []},
    }
    stats = merge_edits(add, remove, parsed, unit="mm")
    assert add["x"] == [1.0]
    assert stats["added"] == 1


def test_export_and_read_file(tmp_path):
    out = export_edits_json(
        {"x": [1.0]}, {"z": [0.5]}, tmp_path / "a" / "edits.json"
    )
    assert out.is_file()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["format"] == FORMAT_NAME
    parsed = read_edits_json(out)
    assert parsed["add"]["x"] == [1.0]
    assert parsed["remove"]["z"] == [0.5]
