"""Feature-aware metal-gap detection for the mesh audit and Mesh Editor.

The P0 toolkit refines critical metal gaps in the openEMS XML.  This module
brings the same rule into the GUI: it finds gaps between metal/port primitives
that actually face each other, checks how many mesh lines already resolve the
gap, and suggests the missing lines.

Ports are included because openEMS models a lumped port as a ``LumpedElement``
and/or ``Excitation`` property with its own box.  A port that sits in a feed
gap must be resolved just like a metal edge.  Polygons, extruded polygons,
cylinders, polyhedra, curves and wires contribute their real AABB (via
``iter_primitive_infos``), not only axis-aligned boxes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

import numpy as np

from app.meshing.preview import PrimitiveInfo, iter_primitive_infos, mesh_lines_from_csx

#: Property kinds that behave like metal for meshing purposes.
METAL_KINDS: tuple[str, ...] = (
    "metal",
    "lossymetal",
    "lossy metal",
    "conductingsheet",
    "conducting sheet",
    "pec",
)
#: Port properties whose boxes must be resolved like metal edges.
PORT_KINDS: tuple[str, ...] = (
    "lumpedelement",
    "lumped element",
    "excitation",
    "mslport",
    "msl port",
)
_NON_GEOMETRY = ("probe", "dump", "resbox", "res_box", "material")

#: Defaults in SI units; callers convert with the project's drawing unit.
DEFAULT_MAX_GAP_M = 2e-3
DEFAULT_MIN_SPACING_M = 1e-7
DEFAULT_LINES_PER_GAP = 3


def _is_metal_kind(kind: str, include_ports: bool) -> bool:
    key = (kind or "").strip().lower()
    if not key or any(token in key for token in _NON_GEOMETRY):
        return False
    if any(token in key for token in METAL_KINDS):
        return True
    return include_ports and any(token in key for token in PORT_KINDS)


def _is_port_kind(kind: str) -> bool:
    key = (kind or "").strip().lower()
    return any(token in key for token in PORT_KINDS)


@dataclass(frozen=True)
class GapSuggestion:
    """One critical gap and the mesh lines that should resolve it."""

    axis: int
    lo: float
    hi: float
    sources: tuple[str, ...]
    existing_lines: int
    suggested_lines: tuple[float, ...]
    involves_port: bool = False

    @property
    def axis_name(self) -> str:
        return "xyz"[self.axis]

    @property
    def width(self) -> float:
        return self.hi - self.lo

    def to_dict(self) -> dict:
        return {
            "axis": self.axis_name,
            "lo": self.lo,
            "hi": self.hi,
            "width": self.width,
            "sources": list(self.sources),
            "existing_lines": self.existing_lines,
            "suggested_lines": list(self.suggested_lines),
            "involves_port": self.involves_port,
        }

    def describe(self, unit: str = "units") -> str:
        port = ", port" if self.involves_port else ""
        return (
            f"{self.axis_name} {self.lo:.5g}..{self.hi:.5g} {unit} "
            f"({self.width:.4g} {unit}, {self.existing_lines} existing line(s){port}): "
            f"add {len(self.suggested_lines)} at "
            + ", ".join(f"{value:.5g}" for value in self.suggested_lines)
        )

    def audit_message(self, unit: str = "units") -> str:
        sources = ", ".join(self.sources[:4])
        if len(self.sources) > 4:
            sources += ", ..."
        return (
            f"Metal gap in {self.axis_name} {self.lo:.5g}..{self.hi:.5g} {unit} "
            f"({self.width:.4g} {unit}; {sources}): {self.existing_lines} "
            f"existing line(s), add {len(self.suggested_lines)} at "
            + ", ".join(f"{value:.5g}" for value in self.suggested_lines)
            + " — Mesh Viewer > Refine metal gaps"
        )


def _coordinate_tolerance(infos: Iterable[PrimitiveInfo]) -> float:
    """Tolerance for float32 CSXCAD bounds (touching faces are not gaps)."""
    magnitude = 1.0
    for info in infos:
        for value in (*info.start, *info.stop):
            try:
                magnitude = max(magnitude, abs(float(value)))
            except (TypeError, ValueError):
                continue
    return max(1e-9, 1e-6 * magnitude)


def _transverse_facing(
    a_start: Sequence[float],
    a_stop: Sequence[float],
    b_start: Sequence[float],
    b_stop: Sequence[float],
    axis: int,
    tolerance: float,
) -> bool:
    transverse = [k for k in range(3) if k != axis]
    overlaps = [
        min(float(a_stop[k]), float(b_stop[k]))
        - max(float(a_start[k]), float(b_start[k]))
        for k in transverse
    ]
    if any(value < -tolerance for value in overlaps):
        return False
    if any(value > tolerance for value in overlaps):
        return True
    # Flat sheets and line-shaped lumped ports have zero extent in one or both
    # transverse axes; they still face each other when those coordinates meet.
    a_degenerate = all(
        float(a_stop[k]) - float(a_start[k]) <= tolerance for k in transverse
    )
    b_degenerate = all(
        float(b_stop[k]) - float(b_start[k]) <= tolerance for k in transverse
    )
    return a_degenerate or b_degenerate


def find_gap_suggestions(
    infos: Iterable[PrimitiveInfo],
    lines: Mapping[str, np.ndarray | Sequence[float]],
    *,
    max_gap_units: float,
    lines_per_gap: int = DEFAULT_LINES_PER_GAP,
    min_spacing_units: float = 1e-4,
    include_ports: bool = True,
) -> list[GapSuggestion]:
    """Find unresolved metal/port gaps and the lines that would resolve them.

    All coordinates are drawing units.  ``lines`` is the current grid per
    axis (``{"x": array, ...}``).  A gap is only suggested when fewer than
    ``lines_per_gap`` lines lie inside it; new lines split the widest
    sub-intervals until that target is reached, so a gap that is already
    resolved is not over-refined.  A new line is omitted when it would come
    closer than ``min_spacing_units`` to an existing one.
    """
    count = max(1, int(lines_per_gap))
    info_list = [info for info in infos if _is_metal_kind(info.kind, include_ports)]
    tolerance = _coordinate_tolerance(info_list)
    axis_lines: dict[int, np.ndarray] = {}
    for axis, name in enumerate("xyz"):
        try:
            axis_lines[axis] = np.sort(np.asarray(lines.get(name, []), dtype=float))
        except (TypeError, ValueError):
            axis_lines[axis] = np.asarray([], dtype=float)

    suggestions: list[GapSuggestion] = []
    for axis in range(3):
        grid = axis_lines[axis]
        if grid.size < 2:
            continue
        ordered = sorted(info_list, key=lambda info: float(info.start[axis]))
        raw: list[tuple[float, float, PrimitiveInfo, PrimitiveInfo, bool]] = []
        for index, first in enumerate(ordered):
            first_stop = float(first.stop[axis])
            for second in ordered[index + 1 :]:
                second_start = float(second.start[axis])
                if second_start <= first_stop + tolerance:
                    continue
                gap = second_start - first_stop
                if gap > max_gap_units + tolerance:
                    break
                if gap <= tolerance:
                    continue
                if not _transverse_facing(
                    first.start,
                    first.stop,
                    second.start,
                    second.stop,
                    axis,
                    tolerance,
                ):
                    continue
                raw.append(
                    (
                        first_stop,
                        second_start,
                        first,
                        second,
                        _is_port_kind(first.kind) or _is_port_kind(second.kind),
                    )
                )
        raw.sort(key=lambda item: (item[0], item[1]))
        merged: list[dict] = []
        for lo, hi, first, second, port in raw:
            if merged and lo <= merged[-1]["hi"] + tolerance:
                item = merged[-1]
                item["hi"] = max(item["hi"], hi)
                item["sources"].extend((_source(first), _source(second)))
                item["port"] = item["port"] or port
            else:
                merged.append(
                    {
                        "lo": lo,
                        "hi": hi,
                        "sources": [_source(first), _source(second)],
                        "port": port,
                    }
                )
        for item in merged:
            lo = float(item["lo"])
            hi = float(item["hi"])
            width = hi - lo
            if width <= min_spacing_units * (count + 1):
                continue
            inside = grid[(grid > lo + tolerance) & (grid < hi - tolerance)]
            if inside.size >= count:
                continue
            if inside.size == 0:
                # Fresh gap: the P0 layout (equally spaced lines) is the most
                # uniform choice.
                added = [
                    lo + width * k / (count + 1) for k in range(1, count + 1)
                ]
                added = [
                    value
                    for value in added
                    if all(
                        abs(value - float(existing)) >= min_spacing_units
                        for existing in grid
                    )
                ]
            else:
                # Partly resolved gap: split the widest sub-intervals until
                # the target number of interior lines is reached.  This never
                # adds three lines to a gap that already has two good ones.
                current = [float(value) for value in inside]
                added = []
                while len(current) < count:
                    intervals = [lo, *current, hi]
                    candidates: list[tuple[float, float, float]] = []
                    for left, right in zip(intervals, intervals[1:]):
                        span = right - left
                        if span <= 2.0 * min_spacing_units:
                            continue
                        candidate = 0.5 * (left + right)
                        if any(
                            abs(candidate - existing) < min_spacing_units
                            for existing in grid
                        ):
                            continue
                        if any(
                            abs(candidate - existing) < min_spacing_units
                            for existing in current
                        ):
                            continue
                        candidates.append(
                            (
                                span,
                                abs(candidate - 0.5 * (lo + hi)),
                                candidate,
                            )
                        )
                    if not candidates:
                        break
                    max_span = max(item[0] for item in candidates)
                    width_tol = max(1e-12, 1e-3 * max_span)
                    eligible = [
                        item
                        for item in candidates
                        if item[0] >= max_span - width_tol
                    ]
                    _, _, candidate = min(
                        eligible, key=lambda item: (item[1], item[2])
                    )
                    current.append(candidate)
                    current.sort()
                    added.append(candidate)
                added.sort()
            if not added:
                continue
            suggestions.append(
                GapSuggestion(
                    axis=axis,
                    lo=lo,
                    hi=hi,
                    sources=tuple(dict.fromkeys(item["sources"])),
                    existing_lines=int(inside.size),
                    suggested_lines=tuple(added),
                    involves_port=bool(item["port"]),
                )
            )
    suggestions.sort(key=lambda suggestion: (suggestion.axis, suggestion.lo))
    return suggestions


def _source(info: PrimitiveInfo) -> str:
    return f"{info.kind} '{info.name}'"


def audit_metal_gaps(
    csx,
    *,
    lines: Mapping[str, np.ndarray | Sequence[float]] | None = None,
    max_gap_units: float = 2.0,
    lines_per_gap: int = DEFAULT_LINES_PER_GAP,
    min_spacing_units: float = 1e-4,
    include_ports: bool = True,
    coord_system: str = "cartesian",
) -> list[GapSuggestion]:
    """Gap suggestions for a built CSX (cartesian grids only)."""
    if coord_system != "cartesian":
        return []
    if lines is None:
        lines = mesh_lines_from_csx(csx)
    infos = iter_primitive_infos(csx, coord_system=coord_system)
    return find_gap_suggestions(
        infos,
        lines,
        max_gap_units=max_gap_units,
        lines_per_gap=lines_per_gap,
        min_spacing_units=min_spacing_units,
        include_ports=include_ports,
    )


def apply_gap_suggestions(
    manual: dict[str, list[float]],
    suggestions: Iterable[GapSuggestion],
    *,
    min_spacing_units: float = 1e-4,
) -> int:
    """Add the suggested lines to ``manual`` (``{"x": [...], ...}``).

    Returns the number of lines actually added.  Existing manual lines closer
    than ``min_spacing_units`` are kept and the duplicate suggestion dropped.
    """
    added = 0
    for suggestion in suggestions:
        axis = suggestion.axis_name
        values = manual.get(axis)
        if not isinstance(values, list):
            values = []
            manual[axis] = values
        for value in suggestion.suggested_lines:
            if any(
                abs(float(value) - float(existing)) < min_spacing_units
                for existing in values
            ):
                continue
            values.append(float(value))
            added += 1
    for axis in manual:
        manual[axis] = sorted(float(value) for value in manual[axis])
    return added


def unit_label(unit_m: float) -> str:
    """Readable label for a drawing unit given as metres per unit."""
    try:
        value = float(unit_m)
    except (TypeError, ValueError):
        return "units"
    for label, factor in (("mm", 1e-3), ("um", 1e-6), ("m", 1.0)):
        if abs(value - factor) <= 1e-12 * max(1.0, factor):
            return label
    return f"{value:g} m"
