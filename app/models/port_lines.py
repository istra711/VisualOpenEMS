"""Axis and geometry helpers for the openEMS 0.37 line ports.

``AddStripLinePort`` and ``AddCPWPort`` need the propagation axis and the
excitation (height/width) axis.  The port box supplies the remaining extent:
a stripline has the strip width, a CPW has the slot width, and both are
zero-thickness along their normal axis.

CurvePort is a one-cell 1-D port and derives its direction from the dominant
Start/Stop delta.
"""

from __future__ import annotations

from typing import Any

_AXES = ("x", "y", "z")


def _axis(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return _AXES[value] if 0 <= value < len(_AXES) else None
    text = str(value).strip().lower()
    return text if text in _AXES else None


def _name(port: Any) -> str:
    return str(getattr(port, "name", "") or "port")


def _coords(port: Any, start, stop):
    begin = list(start if start is not None else getattr(port, "start", []))
    end = list(stop if stop is not None else getattr(port, "stop", []))
    return begin, end


def _extents(begin: list[float], end: list[float]) -> list[float]:
    return [abs(float(end[i]) - float(begin[i])) for i in range(3)]


def _longest_nonzero(ext: list[float]) -> int | None:
    axes = [i for i in range(3) if ext[i] > 0.0]
    if not axes:
        return None
    return max(axes, key=lambda i: ext[i])


def resolve_stripline_axes(port: Any, start=None, stop=None) -> tuple[str, str]:
    """Return ``(prop_dir, height_dir)`` for an ``AddStripLinePort``.

    Height is the zero-extent axis of the port box (Start == Stop there); the
    remaining non-zero extent is the strip width.
    """
    begin, end = _coords(port, start, stop)
    if len(begin) != 3 or len(end) != 3:
        raise ValueError(f"stripline port '{_name(port)}': Start/Stop need 3 coordinates")
    ext = _extents(begin, end)
    prop = _axis(getattr(port, "prop_direction", ""))
    if prop is None:
        idx = _longest_nonzero(ext)
        if idx is None:
            raise ValueError(
                f"stripline port '{_name(port)}': zero-size port box"
            )
        prop = _AXES[idx]

    height = _axis(getattr(port, "exc_direction", ""))
    if height is None:
        pi = _AXES.index(prop)
        candidates = [i for i in range(3) if i != pi and ext[i] == 0.0]
        if len(candidates) != 1:
            raise ValueError(
                f"stripline port '{_name(port)}': the height axis is ambiguous; "
                "set the excitation direction explicitly"
            )
        height = _AXES[candidates[0]]

    if prop == height:
        raise ValueError(
            f"stripline port '{_name(port)}': propagation and height axis are "
            "both the same"
        )
    pi, hi = _AXES.index(prop), _AXES.index(height)
    if ext[pi] <= 0.0:
        raise ValueError(
            f"stripline port '{_name(port)}': the port box needs a length along "
            f"the propagation axis {prop}"
        )
    if ext[hi] > 0.0:
        raise ValueError(
            f"stripline port '{_name(port)}': Start and Stop must be equal along "
            f"the height axis {height} (the port creates the strip there)"
        )
    width = next(i for i in range(3) if i not in (pi, hi))
    if ext[width] <= 0.0:
        raise ValueError(
            f"stripline port '{_name(port)}': the port box needs a strip width "
            "on the transverse axis"
        )
    return prop, height


def resolve_cpw_axes(port: Any, start=None, stop=None) -> tuple[str, str]:
    """Return ``(prop_dir, exc_dir)`` for an ``AddCPWPort``.

    ``exc_dir`` is the direction across the two slots; the remaining axis is
    the CPW normal and must have zero extent.
    """
    begin, end = _coords(port, start, stop)
    if len(begin) != 3 or len(end) != 3:
        raise ValueError(f"cpw port '{_name(port)}': Start/Stop need 3 coordinates")
    ext = _extents(begin, end)
    prop = _axis(getattr(port, "prop_direction", ""))
    if prop is None:
        idx = _longest_nonzero(ext)
        if idx is None:
            raise ValueError(f"cpw port '{_name(port)}': zero-size port box")
        prop = _AXES[idx]
    exc = _axis(getattr(port, "exc_direction", ""))
    if exc is None:
        pi = _AXES.index(prop)
        candidates = [
            i for i in range(3) if i != pi and ext[i] > 0.0
        ]
        if len(candidates) != 1:
            raise ValueError(
                f"cpw port '{_name(port)}': the gap direction is ambiguous; set "
                "the excitation direction explicitly"
            )
        exc = _AXES[candidates[0]]

    if prop == exc:
        raise ValueError(
            f"cpw port '{_name(port)}': propagation and gap direction are both "
            f"'{prop}'"
        )
    pi, ei = _AXES.index(prop), _AXES.index(exc)
    if ext[pi] <= 0.0 or ext[ei] <= 0.0:
        raise ValueError(
            f"cpw port '{_name(port)}': the port box must span the propagation "
            "axis and the gap direction"
        )
    normal = next(i for i in range(3) if i not in (pi, ei))
    if ext[normal] > 0.0:
        raise ValueError(
            f"cpw port '{_name(port)}': Start and Stop must be equal along the "
            f"CPW normal axis {_AXES[normal]}"
        )
    return prop, exc


def stripline_port_error(port: Any, start=None, stop=None) -> str | None:
    name = _name(port)
    try:
        resolve_stripline_axes(port, start, stop)
    except ValueError as exc:
        return str(exc)
    height = float(getattr(port, "strip_height", 0.0) or 0.0)
    if height <= 0.0:
        return f"stripline port '{name}': the height to each ground plane must be > 0"
    return None


def cpw_port_error(port: Any, start=None, stop=None) -> str | None:
    name = _name(port)
    try:
        resolve_cpw_axes(port, start, stop)
    except ValueError as exc:
        return str(exc)
    gap = float(getattr(port, "cpw_gap", 0.0) or 0.0)
    if gap <= 0.0:
        return f"cpw port '{name}': the gap width must be > 0"
    return None


def curve_port_error(port: Any, start=None, stop=None) -> str | None:
    name = _name(port)
    begin, end = _coords(port, start, stop)
    if len(begin) != 3 or len(end) != 3:
        return f"curve port '{name}': Start/Stop need 3 coordinates"
    if all(abs(float(end[i]) - float(begin[i])) <= 0.0 for i in range(3)):
        return f"curve port '{name}': Start and Stop are identical"
    resistance = float(getattr(port, "resistance", 0.0) or 0.0)
    if resistance <= 0.0:
        return f"curve port '{name}': the resistance must be > 0"
    return None
