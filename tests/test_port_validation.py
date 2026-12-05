"""Clear validation for lumped ports with no length along the excitation axis.

openEMS otherwise raises a bare ``LumpedPort: start and stop may not be
identical in excitation direction`` deep inside AddLumpedPort.  The helper is
shared by the Port dialog, the mesh build, the run-script generator and the
AI preflight so every path names the port and the axis.
"""

from __future__ import annotations

import pytest

from app.ai.preflight import preflight
from app.models.port_width import lumped_port_direction_error
from app.models.project import PortDef, Project


def _lumped(**kw) -> PortDef:
    return PortDef(name="in2", type="lumped", **kw)


def test_valid_lumped_port_passes():
    p = _lumped(start=[-1.5, 1.0, 1.6], stop=[1.5, 1.0, 0.0], direction="z")
    assert lumped_port_direction_error(p) is None


def test_zero_length_along_direction_names_port_and_axis():
    # The area port spans X (a sheet) but has no extent along its excitation
    # direction Z - exactly the user-created in2 case.
    p = _lumped(start=[-1.5, 1.0, 1.6175], stop=[1.5, 1.0, 1.6175], direction="z")
    message = lumped_port_direction_error(p)
    assert message is not None
    assert "in2" in message
    assert "direction Z" in message
    assert "1.6175" in message


def test_other_axes_do_not_count_as_excitation_length():
    # Length only along Y, but the port is excited along X -> still invalid.
    p = _lumped(start=[0.0, 0.0, 0.0], stop=[0.0, 2.0, 0.0], direction="x")
    message = lumped_port_direction_error(p)
    assert message is not None
    assert "direction X" in message


def test_msl_ports_are_not_checked_here():
    p = PortDef(name="IN", type="msl", start=[0.0, 0.0, 1.6], stop=[0.0, 12.0, 0.0])
    assert lumped_port_direction_error(p) is None


def test_float32_collapse_is_detected():
    # openEMS receives float32 coordinates: a sub-float32 difference collapses
    # to zero there even though the doubles differ.
    from app.csxcad_builder.quantize import f32

    start = [0.0, 0.0, 1.0]
    stop = [0.0, 0.0, 1.0 + 1e-12]
    p = _lumped(start=start, stop=stop, direction="z")
    assert lumped_port_direction_error(p) is None
    message = lumped_port_direction_error(
        p, start=[f32(x) for x in start], stop=[f32(x) for x in stop]
    )
    assert message is not None


def test_generate_run_script_refuses_zero_length_lumped_port(tmp_path):
    from app.simulation.script_gen import generate_run_script

    project = Project.new_default("zero_lumped")
    project.ports = [
        _lumped(start=[-1.5, 1.0, 1.6], stop=[1.5, 1.0, 1.6], direction="z")
    ]
    with pytest.raises(ValueError) as excinfo:
        generate_run_script(project, tmp_path / "p.fcsim.json", tmp_path, primitives=[])
    text = str(excinfo.value)
    assert "in2" in text and "direction Z" in text
    assert not (tmp_path / "project_run.py").exists()


def test_preflight_reports_direction_zero_length():
    project = Project.new_default("zero_lumped_preflight")
    project.ports = [
        _lumped(start=[-1.5, 1.0, 1.6], stop=[1.5, 1.0, 1.6], direction="z")
    ]
    report = preflight(project, [])
    assert not report.ok
    messages = [issue.message for issue in report.errors]
    assert any("in2" in message and "direction Z" in message for message in messages)
