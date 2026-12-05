"""Cylindrical/spherical shell primitives (shared by openEMS 0.36 and 0.37)."""

from __future__ import annotations

from app.meshing.bounds import cartesian_primitive_bbox
from app.models.project import Project
from app.models.variables import resolve_primitive
from app.simulation.script_gen import generate_run_script


def test_cylindrical_shell_bbox_uses_inner_radius_plus_wall() -> None:
    lo, hi = cartesian_primitive_bbox(
        {
            "kind": "cylindrical_shell",
            "start": [0, 0, 0],
            "stop": [0, 0, 10],
            "radius": 5.0,
            "shell_width": 1.0,
        }
    )
    assert lo == [-6.0, -6.0, 0.0]
    assert hi == [6.0, 6.0, 10.0]


def test_spherical_shell_bbox_uses_inner_radius_plus_wall() -> None:
    lo, hi = cartesian_primitive_bbox(
        {
            "kind": "spherical_shell",
            "center": [1, 2, 3],
            "radius": 5.0,
            "shell_width": 1.0,
        }
    )
    assert lo == [-5.0, -4.0, -3.0]
    assert hi == [7.0, 8.0, 9.0]


def test_shell_expressions_refresh_bounds() -> None:
    prim, errors = resolve_primitive(
        {
            "kind": "spherical_shell",
            "name": "radome",
            "center": [0, 0, 0],
            "radius": 5.0,
            "shell_width": 0.5,
            "expressions": {
                "radius": "R",
                "shell_width": "t",
            },
        },
        {"R": 10.0, "t": 1.5},
    )
    assert errors == []
    assert prim["radius"] == 10.0
    assert prim["shell_width"] == 1.5
    assert prim["start"] == [-11.5, -11.5, -11.5]
    assert prim["stop"] == [11.5, 11.5, 11.5]


def test_generated_script_emits_both_shell_calls(tmp_path) -> None:
    proj = Project.new_default("shells")
    proj.primitives = [
        {
            "kind": "cylindrical_shell",
            "name": "tube",
            "material": "copper",
            "priority": 10,
            "start": [0, 0, 0],
            "stop": [0, 0, 20],
            "radius": 5.0,
            "shell_width": 1.0,
        },
        {
            "kind": "spherical_shell",
            "name": "radome",
            "material": "substrate",
            "priority": 9,
            "center": [0, 0, 20],
            "radius": 8.0,
            "shell_width": 0.8,
        },
    ]
    script = generate_run_script(
        proj, tmp_path / "p.fcsim.json", tmp_path, primitives=proj.primitives
    )
    text = script.read_text(encoding="utf-8")
    assert 'kind == "cylindrical_shell"' in text
    assert "AddCylindricalShell(" in text
    assert 'kind == "spherical_shell"' in text
    assert "AddSphericalShell(" in text
    assert "shell_width" in text
