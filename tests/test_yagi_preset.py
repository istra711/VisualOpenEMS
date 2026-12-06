"""Yagi preset regression: feed not masked, tuned match and element ratios."""

from __future__ import annotations

from app.csxcad_builder.primitives import yagi_antenna_primitives


def _by_name(prims: list[dict]) -> dict[str, dict]:
    return {str(pr.get("name")): pr for pr in prims}


def test_yagi_boom_is_below_the_lumped_port_priority() -> None:
    project, prims = yagi_antenna_primitives()
    boom = _by_name(prims)["boom"]
    elements = _by_name(prims)
    # The generator adds the lumped port with priority 15.  A dielectric boom
    # above that masks the port in the feed gap - the original Yagi bug.
    assert boom["priority"] < 15
    for name in ("reflector", "driven_left", "driven_right", "director_1", "director_2", "director_3"):
        assert elements[name]["priority"] > boom["priority"]
    assignment = next(a for a in project.assignments if a.object_name == "boom")
    assert assignment.priority < 15


def test_yagi_element_lengths_decrease_towards_the_front() -> None:
    project, prims = yagi_antenna_primitives()
    p = _by_name(prims)

    def length(name: str) -> float:
        return abs(float(p[name]["stop"][0]) - float(p[name]["start"][0]))

    port = project.ports[0]
    gap = abs(float(port.stop[0]) - float(port.start[0]))
    driven_total = length("driven_left") + length("driven_right") + gap
    assert length("reflector") > driven_total > length("director_1")
    assert length("director_1") > length("director_2") > length("director_3")


def test_yagi_match_geometry_is_tuned() -> None:
    from openEMS.physical_constants import C0

    lam = C0 / 2.45e9 * 1e3
    project, prims = yagi_antenna_primitives()
    p = _by_name(prims)
    driven_y = float(p["driven_left"]["start"][1])
    driven_x0 = float(p["driven_left"]["start"][0])
    driven_x1 = float(p["driven_right"]["stop"][0])
    assert abs((driven_x1 - driven_x0) - 0.425 * lam) < 1e-6
    assert abs(driven_y) < 1e-9
    port = project.ports[0]
    assert abs(float(port.stop[0]) - float(port.start[0]) - 2.0) < 1e-9


def test_yagi_reflector_spacing_is_twenty_five_percent_lambda() -> None:
    from openEMS.physical_constants import C0

    lam = C0 / 2.45e9 * 1e3
    _project, prims = yagi_antenna_primitives()
    p = _by_name(prims)
    reflector_y = float(p["reflector"]["start"][1])
    assert abs(reflector_y - (-0.250 * lam)) < 1e-6
