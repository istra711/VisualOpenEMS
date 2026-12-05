"""Capability probes: version-neutral feature gating (no solver run)."""

from __future__ import annotations

from pathlib import Path

from app.models.project import PortDef, Project
from app.simulation.capabilities import (
    EngineCapabilities,
    missing_features,
    needs_extended_probe,
    probe_external,
    probe_script,
)


def _caps(**overrides) -> EngineCapabilities:
    payload = {
        "ok": True,
        "python": "3.11.5",
        "openems": "0.0.36",
        "csxcad": "0.6.3",
        "fdtd_methods": [
            "AddLumpedPort",
            "AddMSLPort",
            "AddRectWaveGuidePort",
            "AddWaveGuidePort",
        ],
        "primitive_methods": [
            "AddBox",
            "AddCylinder",
            "AddCylindricalShell",
            "AddSphere",
            "AddSphericalShell",
            "AddPolygon",
            "AddRotPoly",
            "AddWire",
            "AddCurve",
        ],
        "csx_methods": ["AddMetal", "AddMaterial", "AddLumpedElement"],
    }
    payload.update(overrides)
    return EngineCapabilities.from_payload(payload)


def test_payload_roundtrip_and_summary() -> None:
    caps = _caps()
    assert caps.ok
    assert caps.openems == "0.0.36"
    assert "openEMS 0.0.36" in caps.summary()
    failed = EngineCapabilities.from_payload({"ok": False, "error": "boom"})
    assert not failed.ok
    assert "boom" in failed.summary()


def test_037_only_ports_are_detected_by_method_not_version() -> None:
    old = _caps()
    new = _caps(
        openems="0.37.0",
        csxcad="0.7.0",
        fdtd_methods=[
            "AddLumpedPort",
            "AddMSLPort",
            "AddRectWaveGuidePort",
            "AddWaveGuidePort",
            "AddCircWaveGuidePort",
            "AddCoaxialPort",
            "AddStripLinePort",
            "AddCPWPort",
            "AddCurvePort",
        ],
    )
    for port in ("coaxial", "stripline", "cpw", "curve"):
        assert old.supports_port(port) is False
        assert new.supports_port(port) is True
    # The circular waveguide is emulated through the generic method on 0.36.
    assert old.supports_port("circ_waveguide") is True
    assert new.supports_port("circ_waveguide") is True


def test_geometry_shells_are_shared_by_both_versions() -> None:
    old = _caps()
    assert old.supports_primitive("cylindrical_shell")
    assert old.supports_primitive("spherical_shell")
    assert old.supports_primitive("cylinder")
    assert old.supports_primitive("stl")


def test_missing_for_project_names_ports_and_primitives() -> None:
    proj = Project.new_default("caps")
    proj.ports = [
        PortDef(name="IN", type="coaxial", start=[0, 0, 0], stop=[1, 0, 0]),
        PortDef(name="OUT", type="lumped", start=[0, 0, 0], stop=[1, 0, 0]),
    ]
    proj.primitives = [
        {"kind": "box", "name": "b1", "start": [0, 0, 0], "stop": [1, 1, 1]},
        {"kind": "spherical_shell", "name": "radome"},
    ]
    old = _caps()
    assert old.missing_for_project(proj) == ["port 'IN' (coaxial)"]
    assert missing_features(old, proj) == ["port 'IN' (coaxial)"]

    new = _caps(
        openems="0.37.0",
        fdtd_methods=[
            "AddLumpedPort",
            "AddMSLPort",
            "AddRectWaveGuidePort",
            "AddWaveGuidePort",
            "AddCoaxialPort",
        ],
    )
    assert new.missing_for_project(proj) == []


def test_inactive_ports_are_ignored() -> None:
    proj = Project.new_default("caps")
    proj.ports = [
        PortDef(
            name="IN",
            type="coaxial",
            start=[0, 0, 0],
            stop=[1, 0, 0],
            active=False,
        )
    ]
    assert _caps().missing_for_project(proj) == []


def test_only_extended_features_trigger_the_probe() -> None:
    proj = Project.new_default("caps")
    proj.ports = [PortDef(name="P1", type="lumped", start=[0, 0, 0], stop=[1, 0, 0])]
    assert needs_extended_probe(proj) is False
    proj.ports.append(
        PortDef(name="C1", type="coaxial", start=[0, 0, 0], stop=[0, 0, 1])
    )
    assert needs_extended_probe(proj) is True
    proj.ports[-1].active = False
    assert needs_extended_probe(proj) is False


def test_external_probe_without_python_reports_an_error(tmp_path: Path) -> None:
    caps = probe_external(tmp_path / "missing-python.exe")
    assert not caps.ok
    assert "not found" in caps.error


def test_probe_source_is_valid_python() -> None:
    compile(probe_script(), "<capability-probe>", "exec")
