"""Exchange manual mesh edits with the P0 workflow (JSON, millimetres).

The Mesh Editor stores manual additions/removals per axis in
``MeshSpec.manual_mesh_lines`` / ``manual_mesh_lines_removed`` (drawing units).
The P0 toolkit can apply exactly those edits to a study XML and return its own
gap-refine suggestions.  Both directions use one small format:

    {
      "format": "visualopenems-mesh-edits",
      "version": 1,
      "unit": "mm",
      "coord_system": "cartesian",
      "axes": [
        {"name": "x", "add": [...], "remove": [...]},
        {"name": "y", ...}, {"name": "z", ...}
      ]
    }

Coordinates are always millimetres in the file; the GUI converts to/from its
drawing unit.  This module is pure Python (no Qt), so it is testable headless.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Iterable, Mapping

from app.models.project import mm_per_unit

FORMAT_NAME = "visualopenems-mesh-edits"
FORMAT_VERSION = 1
AXES = ("x", "y", "z")


def _finite_sorted(values: Iterable[Any]) -> list[float]:
    out: list[float] = []
    for raw in values or []:
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if math.isfinite(value):
            out.append(value)
    return sorted(set(out))


def _axis_map(axes: Any) -> dict[str, Mapping]:
    entries: Iterable[tuple[Any, Any]]
    if isinstance(axes, Mapping):
        entries = axes.items()
    elif isinstance(axes, list):
        entries = (
            (entry.get("name"), entry) for entry in axes if isinstance(entry, Mapping)
        )
    else:
        return {}
    out: dict[str, Mapping] = {}
    for name, entry in entries:
        key = str(name or "").strip().lower()
        if key in AXES and isinstance(entry, Mapping):
            out[key] = entry
    return out


def edits_payload(
    add: Mapping[str, Iterable[float]] | None,
    remove: Mapping[str, Iterable[float]] | None,
    *,
    unit: str = "mm",
    coord_system: str = "cartesian",
    source: str | None = None,
) -> dict:
    """Build the JSON payload from drawing-unit add/remove dictionaries."""
    scale = mm_per_unit(unit)
    axes = []
    for axis in AXES:
        axes.append(
            {
                "name": axis,
                "add": [
                    round(value * scale, 12)
                    for value in _finite_sorted((add or {}).get(axis, []))
                ],
                "remove": [
                    round(value * scale, 12)
                    for value in _finite_sorted((remove or {}).get(axis, []))
                ],
            }
        )
    payload: dict = {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "unit": "mm",
        "source_unit": str(unit or "mm").lower(),
        "coord_system": str(coord_system or "cartesian").lower(),
        "axes": axes,
    }
    if source:
        payload["source"] = source
    return payload


def parse_edits(payload: Any) -> dict[str, dict[str, list[float]]]:
    """Validate a payload and return add/remove lines in millimetres."""
    if not isinstance(payload, Mapping):
        raise ValueError("Mesh-Edits-JSON muss ein Objekt sein")
    if payload.get("format") != FORMAT_NAME:
        raise ValueError(
            f"Erwartetes Format {FORMAT_NAME!r}, gefunden "
            f"{payload.get('format')!r}"
        )
    try:
        version = int(payload.get("version", 0) or 0)
    except (TypeError, ValueError):
        version = -1
    if version != FORMAT_VERSION:
        raise ValueError(f"Nicht unterstützte Version {payload.get('version')!r}")
    if str(payload.get("coord_system") or "cartesian").lower() != "cartesian":
        raise ValueError("Mesh-Edits werden nur für kartesische Meshes unterstützt")
    unit = str(payload.get("unit") or "mm").strip().lower()
    try:
        factor = mm_per_unit(unit)
    except ValueError:
        raise ValueError(f"Unbekannte Einheit {unit!r}") from None
    axes = _axis_map(payload.get("axes"))
    if not axes:
        raise ValueError("Mesh-Edits-JSON enthält keine x/y/z-Achsen")
    out: dict[str, dict[str, list[float]]] = {
        "add": {axis: [] for axis in AXES},
        "remove": {axis: [] for axis in AXES},
    }
    for axis in AXES:
        entry = axes.get(axis, {})
        for key in ("add", "remove"):
            values = entry.get(key) or []
            if not isinstance(values, (list, tuple)):
                raise ValueError(f"{axis}.{key} muss eine Liste sein")
            converted = []
            for raw in values:
                try:
                    value = float(raw) * factor
                except (TypeError, ValueError):
                    continue
                if math.isfinite(value):
                    converted.append(value)
            out[key][axis] = _finite_sorted(converted)
    return out


def read_edits_json(path: str | Path) -> dict[str, dict[str, list[float]]]:
    """Read a ``visualopenems-mesh-edits`` file (mm)."""
    source = Path(path)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"Datei nicht gefunden: {source}") from None
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"JSON konnte nicht gelesen werden ({source}): {exc}") from exc
    return parse_edits(payload)


def export_edits_json(
    add: Mapping[str, Iterable[float]] | None,
    remove: Mapping[str, Iterable[float]] | None,
    out_path: str | Path,
    *,
    unit: str = "mm",
    coord_system: str = "cartesian",
    source: str | None = None,
) -> Path:
    """Write the edits payload as JSON. Returns the written path."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = edits_payload(
        add, remove, unit=unit, coord_system=coord_system, source=source
    )
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return path


def merge_edits(
    add: dict[str, list[float]],
    remove: dict[str, list[float]],
    parsed_mm: Mapping[str, Mapping[str, Iterable[float]]],
    *,
    unit: str = "mm",
    tolerance: float = 1e-6,
) -> dict:
    """Merge imported edits (mm) into the GUI's drawing-unit dictionaries.

    ``add``/``remove`` are modified in place (the MeshSpec dictionaries).
    Semantics match the Mesh Editor: importing an addition that matches a
    stored removal restores that auto line; importing a removal that matches a
    manual addition drops the addition instead of storing a removal.
    """
    scale = mm_per_unit(unit)
    tol = max(float(tolerance), 0.0)
    stats = {
        "added": 0,
        "removed": 0,
        "restored": 0,
        "dropped_adds": 0,
        "duplicates": 0,
    }

    def close(values: Iterable[float], target: float) -> int | None:
        for index, value in enumerate(values):
            if abs(float(value) - target) <= tol:
                return index
        return None

    for axis in AXES:
        adds = add.get(axis)
        if not isinstance(adds, list):
            adds = []
            add[axis] = adds
        rems = remove.get(axis)
        if not isinstance(rems, list):
            rems = []
            remove[axis] = rems
        incoming_add = [
            float(value) / scale
            for value in (parsed_mm.get("add", {}).get(axis) or [])
        ]
        incoming_remove = [
            float(value) / scale
            for value in (parsed_mm.get("remove", {}).get(axis) or [])
        ]

        for value in incoming_add:
            removed_index = close(rems, value)
            if removed_index is not None:
                rems.pop(removed_index)
                stats["restored"] += 1
                continue
            if close(adds, value) is not None:
                stats["duplicates"] += 1
                continue
            adds.append(value)
            stats["added"] += 1

        for value in incoming_remove:
            add_index = close(adds, value)
            if add_index is not None:
                adds.pop(add_index)
                stats["dropped_adds"] += 1
                continue
            if close(rems, value) is not None:
                stats["duplicates"] += 1
                continue
            rems.append(value)
            stats["removed"] += 1

        add[axis] = _finite_sorted(adds)
        remove[axis] = _finite_sorted(rems)

    stats["total_changes"] = (
        stats["added"]
        + stats["removed"]
        + stats["restored"]
        + stats["dropped_adds"]
    )
    return stats
