"""Coaxial port (openEMS 0.37) generation and validation."""

from __future__ import annotations

from app.models.port_coax import coaxial_port_error
from app.models.project import PortDef, Project
from app.simulation.capabilities import EngineCapabilities
from app.simulation.script_gen import generate_run_script


def _coax(**overrides) -> PortDef:
    data = dict(
        name="coax1",
        type="coaxial",
        start=[0.0, 0.0, 0.0],
        stop=[0.0, 0.0, 10.0],
        direction="z",
        coax_r_i=0.5,
        coax_r_o=1.5,
        coax_r_os=1.8,
        coax_pec_material="copper",
        coax_dielectric_material="",
        excite_port=True,
    )
    data.update(overrides)
    return PortDef(**data)


def test_coaxial_validation_accepts_a_sane_port() -> None:
    assert coaxial_port_error(_coax()) is None


def test_coaxial_validation_names_the_bad_radius_order() -> None:
    assert "r_o" in (coaxial_port_error(_coax(coax_r_o=0.4)) or "")
    assert "r_os" in (coaxial_port_error(_coax(coax_r_os=1.2)) or "")


def test_coaxial_validation_needs_a_propagation_span() -> None:
    err = coaxial_port_error(_coax(stop=[0.0, 0.0, 0.0]))
    assert err is not None and "propagation axis z" in err


def test_generated_script_uses_add_coaxial_port_and_guard(tmp_path) -> None:
    proj = Project.new_default("coax")
    proj.ports = [_coax()]
    script = generate_run_script(
        proj, tmp_path / "p.fcsim.json", tmp_path, primitives=[]
    )
    text = script.read_text(encoding="utf-8")
    assert "deferred_coax" in text
    assert 'hasattr(FDTD, "AddCoaxialPort")' in text
    assert "FDTD.AddCoaxialPort(" in text
    assert "coax_r_i" in text
    assert 'coax_pec_material' in text
    compile(text, str(script), "exec")


def test_capability_gate_blocks_coaxial_on_036() -> None:
    old = EngineCapabilities.from_payload(
        {
            "ok": True,
            "openems": "0.0.36",
            "fdtd_methods": ["AddLumpedPort", "AddMSLPort", "AddRectWaveGuidePort"],
            "primitive_methods": ["AddBox"],
            "csx_methods": ["AddMetal"],
        }
    )
    proj = Project.new_default("coax")
    proj.ports = [_coax()]
    assert old.missing_for_project(proj) == ["port 'coax1' (coaxial)"]


def test_capability_gate_accepts_coaxial_on_037() -> None:
    new = EngineCapabilities.from_payload(
        {
            "ok": True,
            "openems": "0.37.0",
            "fdtd_methods": [
                "AddLumpedPort",
                "AddMSLPort",
                "AddRectWaveGuidePort",
                "AddCoaxialPort",
            ],
            "primitive_methods": ["AddBox"],
            "csx_methods": ["AddMetal"],
        }
    )
    proj = Project.new_default("coax")
    proj.ports = [_coax()]
    assert new.missing_for_project(proj) == []


def test_coaxial_fields_survive_save_and_load(tmp_path) -> None:
    proj = Project.new_default("coax_roundtrip")
    proj.ports = [_coax()]
    path = proj.save(tmp_path / "coax.fcsim.json")
    loaded = Project.load(path)
    port = loaded.ports[0]
    assert port.type == "coaxial"
    assert port.coax_r_i == 0.5
    assert port.coax_r_o == 1.5
    assert port.coax_r_os == 1.8
    assert port.coax_pec_material == "copper"
    assert port.coax_dielectric_material == ""
