"""openEMS 0.37 stripline / CPW / curve ports: validation and generation."""

from __future__ import annotations

from app.models.port_lines import (
    cpw_port_error,
    curve_port_error,
    resolve_cpw_axes,
    resolve_stripline_axes,
    stripline_port_error,
)
from app.models.project import PortDef, Project
from app.simulation.capabilities import EngineCapabilities
from app.simulation.script_gen import generate_run_script


def _strip(**overrides) -> PortDef:
    data = dict(
        name="strip1",
        type="stripline",
        start=[0.0, 0.0, 0.0],
        stop=[10.0, 2.0, 0.0],
        strip_height=0.5,
        metal="copper",
        excite_port=True,
    )
    data.update(overrides)
    return PortDef(**data)


def _cpw(**overrides) -> PortDef:
    data = dict(
        name="cpw1",
        type="cpw",
        start=[0.0, 0.0, 0.0],
        stop=[10.0, 2.0, 0.0],
        cpw_gap=0.2,
        metal="copper",
        excite_port=True,
    )
    data.update(overrides)
    return PortDef(**data)


def _curve(**overrides) -> PortDef:
    data = dict(
        name="curve1",
        type="curve",
        start=[0.0, 0.0, 0.0],
        stop=[0.0, 0.0, 0.5],
        resistance=50.0,
        excite_port=True,
    )
    data.update(overrides)
    return PortDef(**data)


def test_stripline_derives_propagation_height_and_width() -> None:
    assert resolve_stripline_axes(_strip()) == ("x", "z")
    assert stripline_port_error(_strip()) is None
    assert "height" in (stripline_port_error(_strip(strip_height=0.0)) or "")


def test_stripline_rejects_nonzero_height_extent() -> None:
    err = stripline_port_error(_strip(stop=[10.0, 2.0, 1.0]))
    assert err is not None and "height axis" in err


def test_cpw_derives_propagation_and_gap_direction() -> None:
    assert resolve_cpw_axes(_cpw()) == ("x", "y")
    assert cpw_port_error(_cpw()) is None
    assert "gap width" in (cpw_port_error(_cpw(cpw_gap=0.0)) or "")


def test_cpw_rejects_nonzero_normal_extent() -> None:
    err = cpw_port_error(_cpw(stop=[10.0, 2.0, 1.0], exc_direction="y"))
    assert err is not None and "normal axis" in err


def test_curve_valid_and_identical_points() -> None:
    assert curve_port_error(_curve()) is None
    assert curve_port_error(_curve(stop=[0.0, 0.0, 0.0])) is not None
    assert curve_port_error(_curve(resistance=0.0)) is not None


def test_generated_script_emits_all_three_line_ports(tmp_path) -> None:
    proj = Project.new_default("line_ports")
    proj.ports = [_strip(), _cpw(), _curve()]
    script = generate_run_script(
        proj, tmp_path / "p.fcsim.json", tmp_path, primitives=[]
    )
    text = script.read_text(encoding="utf-8")
    assert 'hasattr(FDTD, "AddStripLinePort")' in text
    assert "FDTD.AddStripLinePort(" in text
    assert 'hasattr(FDTD, "AddCPWPort")' in text
    assert "FDTD.AddCPWPort(" in text
    assert 'hasattr(FDTD, "AddCurvePort")' in text
    assert "FDTD.AddCurvePort(" in text
    compile(text, str(script), "exec")


def test_extended_line_ports_are_gated_on_036() -> None:
    old = EngineCapabilities.from_payload(
        {
            "ok": True,
            "openems": "0.0.36",
            "fdtd_methods": ["AddLumpedPort", "AddMSLPort"],
            "primitive_methods": ["AddBox"],
            "csx_methods": ["AddMetal"],
        }
    )
    new = EngineCapabilities.from_payload(
        {
            "ok": True,
            "openems": "0.37.0",
            "fdtd_methods": [
                "AddLumpedPort",
                "AddMSLPort",
                "AddStripLinePort",
                "AddCPWPort",
                "AddCurvePort",
            ],
            "primitive_methods": ["AddBox"],
            "csx_methods": ["AddMetal"],
        }
    )
    proj = Project.new_default("line_ports")
    proj.ports = [_strip(), _cpw(), _curve()]
    assert len(old.missing_for_project(proj)) == 3
    assert new.missing_for_project(proj) == []


def test_line_port_fields_survive_save_and_load(tmp_path) -> None:
    proj = Project.new_default("line_roundtrip")
    proj.ports = [_strip(), _cpw(), _curve()]
    path = proj.save(tmp_path / "line.fcsim.json")
    loaded = Project.load(path)
    by_type = {port.type: port for port in loaded.ports}
    assert by_type["stripline"].strip_height == 0.5
    assert by_type["stripline"].metal == "copper"
    assert by_type["cpw"].cpw_gap == 0.2
    assert by_type["curve"].resistance == 50.0
