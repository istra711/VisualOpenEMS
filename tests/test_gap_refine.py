"""Feature-aware metal/port gap audit for the GUI mesh report."""

from __future__ import annotations

import numpy as np
import pytest

from app.meshing.gap_refine import (
    GapSuggestion,
    apply_gap_suggestions,
    find_gap_suggestions,
)
from app.meshing.preview import PrimitiveInfo


def _info(name: str, kind: str, start, stop) -> PrimitiveInfo:
    return PrimitiveInfo(
        name=name,
        kind=kind,
        start=tuple(float(v) for v in start),
        stop=tuple(float(v) for v in stop),
    )


LINES = {
    "x": np.array([0.0, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0]),
    "y": np.array([0.0, 1.0, 2.0, 3.0, 4.0]),
    "z": np.array([1.0, 1.5]),
}
INFOS = [
    _info("copper#0", "Metal", (0, 0, 1), (1, 1, 1)),
    _info("copper#1", "Metal", (1.5, 0, 1), (2.5, 1, 1)),
    _info("port#0", "LumpedElement", (3, 2, 1), (3.5, 3, 1)),
    _info("copper#2", "Metal", (4, 2, 1), (5, 3, 1)),
]


def test_gap_suggestions_find_metal_and_port_gaps() -> None:
    gaps = find_gap_suggestions(INFOS, LINES, max_gap_units=1.0)
    assert [gap.axis_name for gap in gaps] == ["x", "x"]
    assert (gaps[0].lo, gaps[0].hi) == pytest.approx((1.0, 1.5))
    assert gaps[0].involves_port is False
    assert len(gaps[0].suggested_lines) == 3
    assert (gaps[1].lo, gaps[1].hi) == pytest.approx((3.5, 4.0))
    assert gaps[1].involves_port is True
    assert len(gaps[1].suggested_lines) == 3


def test_gap_suggestions_can_exclude_ports() -> None:
    gaps = find_gap_suggestions(
        INFOS, LINES, max_gap_units=1.0, include_ports=False
    )
    assert len(gaps) == 1
    assert gaps[0].involves_port is False


def test_existing_lines_reduce_the_suggestion() -> None:
    lines = dict(LINES)
    lines["x"] = np.array([0.0, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0])
    gaps = find_gap_suggestions(INFOS, lines, max_gap_units=1.0)
    assert gaps[0].existing_lines == 1
    assert gaps[0].suggested_lines == pytest.approx((1.125, 1.375))


def test_resolved_gap_is_not_suggested() -> None:
    lines = dict(LINES)
    lines["x"] = np.array(
        [0.0, 1.0, 1.125, 1.25, 1.375, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0]
    )
    gaps = find_gap_suggestions(INFOS, lines, max_gap_units=1.0)
    assert [gap.axis_name for gap in gaps] == ["x"]
    assert gaps[0].involves_port is True


def test_min_spacing_keeps_existing_line() -> None:
    lines = dict(LINES)
    lines["x"] = np.array(
        [0.0, 1.0, 1.12499, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0]
    )
    gaps = find_gap_suggestions(
        INFOS, lines, max_gap_units=1.0, min_spacing_units=1e-4
    )
    assert gaps[0].existing_lines == 1
    assert len(gaps[0].suggested_lines) == 2
    assert all(
        abs(value - 1.12499) >= 1e-4 for value in gaps[0].suggested_lines
    )


def test_already_resolved_gap_is_not_over_refined() -> None:
    lines = dict(LINES)
    lines["x"] = np.array(
        [0.0, 1.0, 1.1667, 1.3333, 1.5, 2.5, 3.0, 3.5, 4.0, 5.0]
    )
    gaps = find_gap_suggestions(INFOS, lines, max_gap_units=1.0)
    assert gaps[0].existing_lines == 2
    assert len(gaps[0].suggested_lines) == 1
    assert gaps[0].suggested_lines[0] == pytest.approx(1.25)


def test_line_shaped_port_still_faces_a_sheet() -> None:
    infos = [
        _info("port#0", "LumpedElement", (3.25, 2, 1), (3.25, 2, 2)),
        _info("copper#0", "Metal", (4, 2, 1), (5, 2, 1)),
    ]
    lines = {
        "x": np.array([0.0, 3.25, 4.0, 5.0]),
        "y": np.array([0.0, 2.0]),
        "z": np.array([1.0, 1.5, 2.0]),
    }
    gaps = find_gap_suggestions(infos, lines, max_gap_units=1.0)
    assert len(gaps) == 1
    assert gaps[0].involves_port is True
    assert (gaps[0].lo, gaps[0].hi) == pytest.approx((3.25, 4.0))


def test_apply_gap_suggestions_is_deduplicated() -> None:
    gaps = find_gap_suggestions(INFOS, LINES, max_gap_units=1.0)
    manual = {"x": [1.25]}
    added = apply_gap_suggestions(manual, gaps, min_spacing_units=1e-4)
    assert added == 5
    assert manual["x"] == pytest.approx(
        [1.125, 1.25, 1.375, 3.625, 3.75, 3.875]
    )


def test_validate_mesh_reports_port_gap() -> None:
    pytest.importorskip("CSXCAD")
    from CSXCAD import ContinuousStructure

    from app.meshing.rules import MeshTargets
    from app.meshing.validators import validate_mesh

    csx = ContinuousStructure()
    grid = csx.GetGrid()
    grid.SetDeltaUnit(1e-3)
    grid.SetLines("x", [0, 1, 1.5, 2, 2.5, 3, 3.5, 4, 5])
    grid.SetLines("y", [0, 1, 2, 3, 4])
    grid.SetLines("z", [1, 1.5])
    metal = csx.AddMetal("copper")
    metal.AddBox([0, 0, 1], [1, 1, 1])
    metal.AddBox([1.5, 0, 1], [2.5, 1, 1])
    metal.AddBox([4, 2, 1], [5, 3, 1])
    port = csx.AddLumpedElement("port", ny=2, caps=True, R=50)
    port.AddBox([3, 2, 1], [3.5, 3, 1])
    targets = MeshTargets(
        f_max_hz=1e9,
        eps_max=1.0,
        unit_m=1e-3,
        lambda_min_m=0.3,
        lambda_min_units=300.0,
        max_cell_units=30.0,
        target_cell_units=20.0,
    )
    report = validate_mesh(csx, targets, ports=[])
    assert report.ok
    assert len(report.gap_suggestions) == 2
    assert report.stats["metal_gaps"] == 2
    assert report.stats["metal_gap_lines"] == 6
    issues = [issue for issue in report.issues if issue.code == "metal_gap"]
    assert len(issues) == 2
    assert issues[0].severity == "warning"
    assert "Refine metal gaps" in issues[0].message
    assert any("port" in issue.message.lower() for issue in issues)


def test_validate_mesh_reports_polygon_gap() -> None:
    pytest.importorskip("CSXCAD")
    from CSXCAD import ContinuousStructure

    from app.meshing.rules import MeshTargets
    from app.meshing.validators import validate_mesh

    csx = ContinuousStructure()
    grid = csx.GetGrid()
    grid.SetDeltaUnit(1e-3)
    grid.SetLines("x", [0, 1, 1.5, 2.5])
    grid.SetLines("y", [0, 1])
    grid.SetLines("z", [1, 1.5])
    metal = csx.AddMetal("copper")
    metal.AddBox([0, 0, 1], [1, 1, 1])
    # z-normal polygon: X1/X2 map to x/y; the audit must use its real AABB.
    metal.AddPolygon([[1.5, 2.5, 2.5, 1.5], [0, 0, 1, 1]], 2, 1)
    targets = MeshTargets(
        f_max_hz=1e9,
        eps_max=1.0,
        unit_m=1e-3,
        lambda_min_m=0.3,
        lambda_min_units=300.0,
        max_cell_units=30.0,
        target_cell_units=20.0,
    )
    report = validate_mesh(csx, targets, ports=[])
    assert report.ok
    assert len(report.gap_suggestions) == 1
    gap = report.gap_suggestions[0]
    assert (gap.lo, gap.hi) == pytest.approx((1.0, 1.5))
    # copper#1 is the polygon primitive (the box is copper#0).
    assert any("copper#1" in source for source in gap.sources)


def test_validate_mesh_can_disable_gap_audit() -> None:
    pytest.importorskip("CSXCAD")
    from CSXCAD import ContinuousStructure

    from app.meshing.rules import MeshTargets
    from app.meshing.validators import validate_mesh

    csx = ContinuousStructure()
    grid = csx.GetGrid()
    grid.SetDeltaUnit(1e-3)
    grid.SetLines("x", [0, 1, 1.5, 2])
    grid.SetLines("y", [0, 1])
    grid.SetLines("z", [1, 1.5])
    metal = csx.AddMetal("copper")
    metal.AddBox([0, 0, 1], [1, 1, 1])
    metal.AddBox([1.5, 0, 1], [2, 1, 1])
    targets = MeshTargets(
        f_max_hz=1e9,
        eps_max=1.0,
        unit_m=1e-3,
        lambda_min_m=0.3,
        lambda_min_units=300.0,
        max_cell_units=30.0,
        target_cell_units=20.0,
    )
    report = validate_mesh(csx, targets, ports=[], check_metal_gaps=False)
    assert report.gap_suggestions == []
    assert not [issue for issue in report.issues if issue.code == "metal_gap"]
