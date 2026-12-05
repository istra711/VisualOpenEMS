"""Pure tests for the Mesh-Editor manual line overrides (app.meshing.manual_mesh)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from CSXCAD import ContinuousStructure

from app.meshing.manual_mesh import apply_manual_mesh_lines


def _csx():
    csx = ContinuousStructure()
    g = csx.GetGrid()
    g.SetLines(0, [-30.0, -1.0, 0.0, 1.0, 30.0])
    g.SetLines(1, [-30.0, -1.0, 0.0, 1.0, 30.0])
    g.SetLines(2, [-30.0, -1.0, 0.0, 1.0, 30.0])
    return csx


def _lines(csx, d):
    return sorted(float(v) for v in np.asarray(csx.GetGrid().GetLines(d), float))


def test_no_overrides_is_noop():
    csx = _csx()
    before = _lines(csx, 0)
    assert apply_manual_mesh_lines(csx, SimpleNamespace()) == {}
    assert _lines(csx, 0) == before


def test_added_line_is_inserted():
    csx = _csx()
    mesh = SimpleNamespace(manual_mesh_lines={"x": [5.0]})
    stats = apply_manual_mesh_lines(csx, mesh)
    assert stats["x"]["added"] == 1
    assert 5.0 in _lines(csx, 0)


def test_removed_auto_line_is_dropped():
    csx = _csx()
    mesh = SimpleNamespace(manual_mesh_lines_removed={"z": [0.0]})
    stats = apply_manual_mesh_lines(csx, mesh)
    assert stats["z"]["removed"] == 1
    assert 0.0 not in _lines(csx, 2)


def test_duplicate_add_is_ignored():
    csx = _csx()
    mesh = SimpleNamespace(manual_mesh_lines={"y": [1.0, 1.0, 7.0]})
    stats = apply_manual_mesh_lines(csx, mesh)
    assert stats["y"]["added"] == 1  # 1.0 already on the grid, only 7.0 is new
    assert _lines(csx, 1).count(1.0) == 1


def test_add_outside_domain_is_ignored():
    csx = _csx()  # x lines only within [-30, 30]
    mesh = SimpleNamespace(manual_mesh_lines={"x": [500.0, 5.0]})
    stats = apply_manual_mesh_lines(csx, mesh)
    assert stats["x"]["added"] == 1  # only the in-domain 5.0
    assert stats["x"]["outside"] == [500.0]
    assert 500.0 not in _lines(csx, 0)
    assert 5.0 in _lines(csx, 0)


def test_removal_snaps_to_nearest_line_when_mesh_moved():
    # a slightly changed auto mesh shifts the line; the removal must still hit
    # the nearest grid line instead of becoming a silent no-op
    csx = _csx()
    g = csx.GetGrid()
    g.SetLines(0, [-30.0, -1.05, 0.05, 1.05, 30.0])  # shifted by ~0.05
    mesh = SimpleNamespace(manual_mesh_lines_removed={"x": [0.0]})
    stats = apply_manual_mesh_lines(csx, mesh)
    assert stats["x"]["removed"] == 1
    assert stats["x"]["missed"] == []
    assert stats["x"]["drift"] == pytest.approx(0.05, abs=1e-9)
    assert 0.05 not in _lines(csx, 0)  # the nearest line went away
    assert -1.05 in _lines(csx, 0)


def test_removal_reports_miss_when_no_line_near():
    csx = _csx()  # x lines only at -30,-1,0,1,30
    mesh = SimpleNamespace(manual_mesh_lines_removed={"x": [500.0]})
    stats = apply_manual_mesh_lines(csx, mesh)
    assert stats["x"]["removed"] == 0
    assert stats["x"]["missed"] == [500.0]


def test_remove_then_add_same_coord():
    csx = _csx()
    mesh = SimpleNamespace(
        manual_mesh_lines={"x": [2.0]},
        manual_mesh_lines_removed={"x": [2.0]},
    )
    apply_manual_mesh_lines(csx, mesh)
    # removed then re-added -> exactly one line at 2.0
    assert _lines(csx, 0).count(2.0) == 1


def test_near_duplicate_auto_line_is_moved_to_manual_coordinate():
    # easyMesh's smoothed line can sit ~1 µm off the exact metal edge.  The
    # manual edge must MOVE that line, not add a second one (micro-cell).
    csx = _csx()
    g = csx.GetGrid()
    g.SetLines(0, [-30.0, -1.0005, 0.0, 1.0005, 30.0])
    mesh = SimpleNamespace(
        manual_mesh_lines={"x": [1.0]},
        min_cellsize=0.105,
    )
    stats = apply_manual_mesh_lines(csx, mesh)
    assert stats["x"]["replaced"] == 1
    assert stats["x"]["added"] == 0
    lines = _lines(csx, 0)
    assert 1.0 in lines
    assert 1.0005 not in lines


def test_two_manual_lines_keep_a_genuine_tiny_gap():
    # A manual line is never moved onto another manual line: a deliberately
    # tiny gap between two manual lines must survive.
    csx = _csx()
    g = csx.GetGrid()
    g.SetLines(0, [-30.0, 0.0, 30.0])
    mesh = SimpleNamespace(
        manual_mesh_lines={"x": [0.0002, 0.0008]},
        min_cellsize=0.105,
    )
    stats = apply_manual_mesh_lines(csx, mesh)
    lines = _lines(csx, 0)
    assert 0.0002 in lines
    assert 0.0008 in lines
    assert stats["x"]["replaced"] == 1
    assert stats["x"]["added"] == 1


def test_exact_auto_match_is_marked_manual():
    # A manual line that already exists on the grid must not be moved away by
    # the next manual line of the same edge pair.
    csx = _csx()
    g = csx.GetGrid()
    g.SetLines(0, [-30.0, 1.0, 30.0])
    mesh = SimpleNamespace(
        manual_mesh_lines={"x": [1.0, 1.05]},
        min_cellsize=0.105,
    )
    stats = apply_manual_mesh_lines(csx, mesh)
    lines = _lines(csx, 0)
    assert 1.0 in lines
    assert 1.05 in lines
    assert stats["x"]["replaced"] == 0
    assert stats["x"]["added"] == 1


def test_cylindrical_is_skipped():
    csx = _csx()
    mesh = SimpleNamespace(manual_mesh_lines={"x": [5.0]})
    assert apply_manual_mesh_lines(csx, mesh, coord_system="cylindrical") == {}
    assert 5.0 not in _lines(csx, 0)
