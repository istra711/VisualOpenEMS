"""Estimate the disk space a run's field dumps and NF2FF box will need.

openEMS writes HDF5 dumps while the solver runs.  A full 3D time-domain dump
is ``cells * 3 components * 4 bytes * time samples`` — easily hundreds of
gigabytes for a PCB-scale box.  If the disk fills, the solver does not abort:
the HDF5 files end up truncated (`stored_eof > eof`) and the post-processing
has no data (no antenna pattern, skipped VTK frames).

The GUI runs this estimate before a simulation so the user can reduce/disable
a large dump instead of discovering the truncated files afterwards.
"""

from __future__ import annotations

import math
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

C0 = 299792458.0

#: openEMS stores roughly this many samples per period of f_max (Nyquist/4).
_TIME_OVERSAMPLING = 4.0
#: Safety margin on the estimate (HDF5 metadata, alignment, partial frames).
DEFAULT_SAFETY = 1.15


@dataclass(frozen=True)
class DumpEstimate:
    """Estimated output of one dump (or the six NF2FF faces)."""

    name: str
    kind: str
    bytes: int
    frames: int
    cells: int
    detail: str


@dataclass(frozen=True)
class RunDiskEstimate:
    """All enabled dumps plus the NF2FF faces for one run."""

    dumps: tuple[DumpEstimate, ...]
    total_bytes: int
    free_bytes: int
    safety: float = DEFAULT_SAFETY

    @property
    def fits(self) -> bool:
        return self.total_bytes <= max(0, self.free_bytes * 0.8)

    @property
    def largest(self) -> tuple[DumpEstimate, ...]:
        return tuple(sorted(self.dumps, key=lambda item: item.bytes, reverse=True))

    def summary_lines(self, limit: int = 6) -> list[str]:
        lines = [
            f"Estimated run output: {format_bytes(self.total_bytes)} "
            f"(+{max(0, self.safety - 1.0):.0%} safety margin)",
            f"Free disk space: {format_bytes(self.free_bytes)}",
        ]
        if self.dumps:
            lines.append("Largest dumps:")
            for item in self.largest[: max(1, int(limit))]:
                lines.append(
                    f"  {item.name} [{item.kind}]: ~{format_bytes(item.bytes)} "
                    f"({item.detail})"
                )
        return lines


def format_bytes(value: float) -> str:
    """Human-readable binary size (B/KB/MB/GB/TB)."""
    number = float(value)
    sign = "-" if number < 0 else ""
    number = abs(number)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if number < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{sign}{number:.0f} B"
            return f"{sign}{number:.1f} {unit}"
        number /= 1024.0
    return f"{sign}{number:.1f} TB"


def _axis_lines(mesh_lines: dict[str, Any], axis: str) -> np.ndarray:
    try:
        arr = np.asarray(mesh_lines.get(axis, []), dtype=float).ravel()
    except (TypeError, ValueError):
        return np.asarray([], dtype=float)
    arr = arr[np.isfinite(arr)]
    return np.sort(arr)


def _cells_in_box(lines: np.ndarray, lo: float, hi: float, sub: int = 1) -> int:
    """Mesh cells of a dump box along one axis (at least one)."""
    try:
        lo_f, hi_f = float(lo), float(hi)
    except (TypeError, ValueError):
        return 1
    if hi_f < lo_f:
        lo_f, hi_f = hi_f, lo_f
    sub = max(1, int(sub or 1))
    if lines.size < 2 or hi_f <= lo_f:
        return 1
    tol = 1e-9 * max(1.0, abs(lo_f), abs(hi_f))
    count = int(np.count_nonzero((lines >= lo_f - tol) & (lines <= hi_f + tol)))
    cells = max(1, count - 1)
    return max(1, int(math.ceil(cells / sub)))


def _estimate_timestep(mesh_lines: dict[str, Any], unit_m: float) -> float | None:
    """CFL timestep from the smallest cell (seconds), or None."""
    smallest: list[float] = []
    for axis in "xyz":
        lines = _axis_lines(mesh_lines, axis)
        if lines.size < 2:
            continue
        delta = np.diff(lines)
        delta = delta[delta > 0]
        if delta.size:
            smallest.append(float(delta.min()) * float(unit_m))
    if not smallest:
        return None
    while len(smallest) < 3:
        smallest.append(min(smallest))
    dx, dy, dz = smallest[:3]
    try:
        return 1.0 / (
            C0 * math.sqrt(1.0 / dx**2 + 1.0 / dy**2 + 1.0 / dz**2)
        )
    except (ZeroDivisionError, ValueError):
        return None


def _time_frames(max_timesteps: int, f_max: float, dt: float | None) -> int:
    """Stored time samples for a TD dump (Nyquist/4 sampling)."""
    steps = max(1, int(max_timesteps or 1))
    if not dt or not f_max or dt <= 0 or f_max <= 0:
        return steps
    nyquist_steps = 1.0 / (2.0 * f_max * dt)
    every = max(1, int(round(nyquist_steps / _TIME_OVERSAMPLING)))
    return max(1, int(math.ceil(steps / every)))


def _box_cells(
    mesh_lines: dict[str, Any], start, stop, sub_sampling
) -> tuple[int, int, int]:
    if start is None or stop is None:
        return 1, 1, 1
    subs = list(sub_sampling or [])
    subs += [1] * (3 - len(subs))
    return tuple(
        _cells_in_box(
            _axis_lines(mesh_lines, axis),
            start[index],
            stop[index],
            subs[index],
        )
        for index, axis in enumerate("xyz")
    )


def _dump_estimate(
    mesh_lines: dict[str, Any], dump, td_frames: int
) -> DumpEstimate:
    """Estimate one dump (with an already computed TD frame count)."""
    nx, ny, nz = _box_cells(
        mesh_lines,
        getattr(dump, "start", None),
        getattr(dump, "stop", None),
        getattr(dump, "sub_sampling", None),
    )
    cells = nx * ny * nz
    if bool(getattr(dump, "frequency_domain", False)):
        frequencies = list(getattr(dump, "frequencies", None) or [])
        if not frequencies:
            frequency = float(getattr(dump, "frequency", 0.0) or 0.0)
            frequencies = [frequency] if frequency > 0 else []
        frames = max(1, len(frequencies))
        bytes_per_frame = cells * 3 * 8  # complex64, 3 components
        kind = "FD"
        detail = f"{nx}x{ny}x{nz} cells, {frames} frequency step(s)"
    else:
        frames = td_frames
        bytes_per_frame = cells * 3 * 4  # float32, 3 components
        kind = "TD"
        detail = f"{nx}x{ny}x{nz} cells, {frames} time step(s)"
    return DumpEstimate(
        name=str(getattr(dump, "name", "dump") or "dump"),
        kind=kind,
        bytes=int(bytes_per_frame * frames),
        frames=frames,
        cells=cells,
        detail=detail,
    )


def _timing_context(project, mesh_lines: dict[str, Any]):
    """``(unit_m, f_max, max_timesteps, dt, td_frames)`` for a project."""
    mesh = getattr(project, "mesh", None)
    sim = getattr(project, "sim", None)
    try:
        unit_m = float(mesh.unit_to_meters()) if mesh is not None else 1e-3
    except Exception:  # noqa: BLE001
        unit_m = 1e-3
    try:
        f_max = max(
            float(getattr(mesh, "start_frequency", 0.0) or 0.0),
            float(getattr(mesh, "stop_frequency", 0.0) or 0.0),
            float(getattr(mesh, "target_frequency", 0.0) or 0.0),
        )
    except (TypeError, ValueError):
        f_max = 0.0
    try:
        max_ts = max(1, int(getattr(sim, "max_timesteps", 0) or 50000))
    except (TypeError, ValueError):
        max_ts = 50000
    dt = _estimate_timestep(mesh_lines, unit_m)
    return unit_m, f_max, max_ts, dt, _time_frames(max_ts, f_max, dt)


def estimate_dump(
    project, mesh_lines: dict[str, Any], dump
) -> DumpEstimate | None:
    """Estimate one dump for the live size label in the dump dialog."""
    if not bool(getattr(dump, "enabled", True)):
        return None
    _unit, _f_max, _max_ts, _dt, td_frames = _timing_context(project, mesh_lines)
    return _dump_estimate(mesh_lines, dump, td_frames)


def estimate_run_disk_usage(
    project,
    mesh_lines: dict[str, Any],
    *,
    free_bytes: int | None = None,
    safety: float = DEFAULT_SAFETY,
) -> RunDiskEstimate:
    """Estimate the output of all enabled dumps and the NF2FF box.

    ``mesh_lines`` are the built grid coordinates in drawing units.  The
    estimate is an upper bound: openEMS stops earlier when the end criterion
    is reached, and TD sampling may be slightly coarser.
    """
    sim = getattr(project, "sim", None)
    _unit, _f_max, _max_ts, _dt, td_frames = _timing_context(project, mesh_lines)

    dumps: list[DumpEstimate] = []
    if bool(getattr(sim, "field_dumps_enabled", True)):
        for dump in getattr(project, "dumps", []) or []:
            if not bool(getattr(dump, "enabled", True)):
                continue
            dumps.append(_dump_estimate(mesh_lines, dump, td_frames))

    nf2ff = getattr(project, "nf2ff", None)
    if (
        nf2ff is not None
        and bool(getattr(sim, "nf2ff_enabled", True))
        and bool(getattr(nf2ff, "enabled", True))
    ):
        nx, ny, nz = _box_cells(
            mesh_lines,
            getattr(nf2ff, "start", None),
            getattr(nf2ff, "stop", None),
            (1, 1, 1),
        )
        # six faces (two per axis), E and H, three components, float32
        face_cells = 2 * (nx * ny + nx * nz + ny * nz)
        cells = max(1, face_cells)
        frames = td_frames
        dumps.append(
            DumpEstimate(
                name="NF2FF",
                kind="NF2FF",
                bytes=int(cells * frames * 2 * 3 * 4),
                frames=frames,
                cells=cells,
                detail=f"{nx}x{ny}x{nz} box, 6 faces, {frames} time step(s)",
            )
        )

    total = int(sum(item.bytes for item in dumps) * max(1.0, float(safety)))
    total += 512 * 1024 * 1024  # HDF5 metadata / project files
    if free_bytes is None:
        try:
            free_bytes = int(shutil.disk_usage(Path.cwd()).free)
        except OSError:
            free_bytes = 0
    return RunDiskEstimate(
        dumps=tuple(dumps),
        total_bytes=total,
        free_bytes=max(0, int(free_bytes)),
        safety=max(1.0, float(safety)),
    )
