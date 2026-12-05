"""Validation for coaxial ports (openEMS 0.37 ``AddCoaxialPort``)."""

from __future__ import annotations

from typing import Any


def coaxial_port_error(
    port: Any,
    start: list[float] | None = None,
    stop: list[float] | None = None,
) -> str | None:
    """Return a user-facing error for an invalid coaxial port, or ``None``.

    ``start``/``stop`` may be the float32-quantised coordinates the generated
    script will use; otherwise the port's own coordinates are checked.
    """
    name = str(getattr(port, "name", "?") or "?")
    direction = str(getattr(port, "direction", "") or "").strip().lower()
    if direction not in ("x", "y", "z"):
        return (
            f"coaxial port '{name}': the propagation direction must be x, y or z "
            "(set it in the Port dialog)"
        )
    axis = "xyz".index(direction)
    begin = list(start if start is not None else getattr(port, "start", []))
    end = list(stop if stop is not None else getattr(port, "stop", []))
    if len(begin) != 3 or len(end) != 3:
        return f"coaxial port '{name}': Start and Stop need three coordinates"
    if abs(float(end[axis]) - float(begin[axis])) <= 0.0:
        return (
            f"coaxial port '{name}': Start and Stop must differ along the "
            f"propagation axis {direction}"
        )

    try:
        r_i = float(getattr(port, "coax_r_i", 0.0) or 0.0)
        r_o = float(getattr(port, "coax_r_o", 0.0) or 0.0)
        r_os = float(getattr(port, "coax_r_os", 0.0) or 0.0)
    except (TypeError, ValueError):
        return f"coaxial port '{name}': the radii are not valid numbers"
    if r_i <= 0.0:
        return f"coaxial port '{name}': the inner-conductor radius must be > 0"
    if r_o <= r_i:
        return (
            f"coaxial port '{name}': the dielectric outer radius r_o must be "
            "larger than the inner radius r_i"
        )
    if r_os <= r_o:
        return (
            f"coaxial port '{name}': the outer-conductor radius r_os must be "
            "larger than r_o"
        )
    return None
