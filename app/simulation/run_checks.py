"""Pre-run checks for simulation settings (Qt-free).

The openEMS engine prints the warnings that matter for an antenna pattern only
after the run has already started:

* ``max_timesteps`` below the mesh/sweep recommendation,
* fewer than three excitation periods,
* an NF2FF box in the reactive near field or off its own centre.

By then the staged folder exists and the user has already paid the setup cost.
This module evaluates the same conditions beforehand so the GUI can ask, repair
or abort.  It deliberately does not change the project: :func:`apply_repairs`
performs the safe, non-structural fixes (timesteps and NF2FF centre).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

#: Values stored in ``SimSpec.run_check_mode``.
RUN_CHECK_MODES: tuple[str, ...] = ("ask", "abort", "warn", "ignore")
DEFAULT_RUN_CHECK_MODE = "ask"
#: Lower bound used when no built-mesh timing is available.
DEFAULT_RECOMMENDED_TS = 150_000
#: ``Simulation Parameters -> Max timesteps`` upper bound.
MAX_TIMESTEPS = 20_000_000


def normalize_run_check_mode(value: object) -> str:
    """Map stored/unknown values to a known mode (default: ``ask``)."""
    text = str(value or "").strip().lower()
    return text if text in RUN_CHECK_MODES else DEFAULT_RUN_CHECK_MODE


def run_check_mode_label(mode: object) -> str:
    labels = {
        "ask": "Ask before starting",
        "abort": "Abort on problems",
        "warn": "Warn in log and continue",
        "ignore": "Ignore (no pre-check)",
    }
    return labels[normalize_run_check_mode(mode)]


@dataclass
class RunIssue:
    """One condition that can spoil a run or its far-field result."""

    code: str
    severity: str  # "error" | "warning"
    title: str
    detail: str
    fixable: bool = False
    fix_label: str = ""


@dataclass
class RunCheckResult:
    """Outcome of :func:`check_run`."""

    issues: list[RunIssue] = field(default_factory=list)
    recommended_timesteps: int = DEFAULT_RECOMMENDED_TS
    recommended_reason: str = ""
    excitation_hz: float = 0.0
    excitation_required_ts: int = 0

    @property
    def has_issues(self) -> bool:
        return bool(self.issues)

    @property
    def can_repair(self) -> bool:
        return any(issue.fixable for issue in self.issues)

    @property
    def codes(self) -> set[str]:
        return {issue.code for issue in self.issues}


def excitation_frequency_hz(project: Any) -> float:
    """Highest frequency the excitation meaningfully drives (Hz).

    openEMS uses this for its "three times the excitation" warning.  Gauss is
    centred at f0 with corner fc, a sinus at f0, and the broadband step/dirac
    waveforms at the band's upper edge.
    """
    from app.simulation.excitation import normalize_kind

    mesh = project.mesh
    f0 = float(getattr(mesh, "target_frequency", 0.0) or 0.0)
    if f0 <= 0.0:
        f0 = 0.5 * (
            float(getattr(mesh, "start_frequency", 0.0) or 0.0)
            + float(getattr(mesh, "stop_frequency", 0.0) or 0.0)
        )
    fc = max(
        1.0e6,
        0.5
        * abs(
            float(getattr(mesh, "stop_frequency", 0.0) or 0.0)
            - float(getattr(mesh, "start_frequency", 0.0) or 0.0)
        ),
    )
    kind = normalize_kind(getattr(mesh, "excitation", "gauss"))
    if kind == "sinus":
        return max(f0, 1.0)
    if kind in {"step", "dirac"}:
        return max(
            float(getattr(mesh, "start_frequency", 0.0) or 0.0),
            float(getattr(mesh, "stop_frequency", 0.0) or 0.0),
            f0,
            1.0,
        )
    return max(f0 + fc, 1.0)


def recommended_timesteps(
    project: Any,
    timing: Any | None = None,
) -> tuple[int, str]:
    """Recommend NrTS from the built mesh, with a conservative floor.

    ``timing`` is the :class:`app.meshing.timing.MeshTiming` of the last mesh
    build.  Without it the historical 150,000 floor is used; the run remains
    valid, it is just not tailored to the mesh/sweep.
    """
    recommended = DEFAULT_RECOMMENDED_TS
    reason = "minimum recommendation (build the mesh for a tailored value)"
    if timing is not None:
        try:
            from app.meshing.timing import suggested_nr_ts

            n, why = suggested_nr_ts(timing)
            if int(n) > recommended:
                recommended = int(n)
                reason = why
        except Exception:  # noqa: BLE001 - advice must not block a run
            pass
    dt = _timestep_seconds(timing)
    f_exc = excitation_frequency_hz(project)
    if dt > 0.0:
        n_exc = int(math.ceil(3.0 / f_exc / dt))
        if n_exc > recommended:
            recommended = n_exc
            reason = (
                f"three excitation periods at {f_exc / 1e9:.4g} GHz "
                f"(dt={dt * 1e12:.4g} ps)"
            )
    recommended = int(math.ceil(max(1, recommended) / 10_000.0) * 10_000)
    return min(max(recommended, 1_000), MAX_TIMESTEPS), reason


def required_excitation_timesteps(project: Any, timing: Any | None = None) -> int:
    """NrTS that covers three periods of the excitation (0 if unknown)."""
    dt = _timestep_seconds(timing)
    if dt <= 0.0:
        return 0
    return max(1, int(math.ceil(3.0 / excitation_frequency_hz(project) / dt)))


def _timestep_seconds(timing: Any | None) -> float:
    if timing is None:
        return 0.0
    try:
        return float(
            getattr(timing, "dt_dielectric_s", 0.0)
            or getattr(timing, "dt_courant_s", 0.0)
            or 0.0
        )
    except (TypeError, ValueError):
        return 0.0


def check_run(
    project: Any,
    primitives: list[dict] | None = None,
    timing: Any | None = None,
) -> RunCheckResult:
    """Collect the warnings that would otherwise appear after the run started."""
    result = RunCheckResult()
    mesh = project.mesh
    sim = project.sim
    unit_m = float(getattr(mesh, "unit_to_meters", lambda: 0.001)())
    unit = _unit_name(unit_m)

    recommended, why = recommended_timesteps(project, timing)
    result.recommended_timesteps = recommended
    result.recommended_reason = why
    result.excitation_hz = excitation_frequency_hz(project)
    result.excitation_required_ts = required_excitation_timesteps(project, timing)

    user_ts = int(getattr(sim, "max_timesteps", 0) or 0)
    if user_ts <= 0 or user_ts < recommended:
        result.issues.append(
            RunIssue(
                code="max_timesteps_low",
                severity="warning",
                title=f"Too few timesteps ({user_ts:,})",
                detail=(
                    f"max_timesteps={user_ts:,} is below the recommendation of "
                    f"{recommended:,} ({why}). The solver can stop before the "
                    "antenna pattern settles; the far-field plot may be missing "
                    "or unreliable."
                ),
                fixable=True,
                fix_label=f"Raise max_timesteps to {recommended:,}",
            )
        )

    dt = _timestep_seconds(timing)
    if dt > 0.0 and user_ts > 0:
        needed = result.excitation_required_ts
        if needed and user_ts < needed:
            covered_ns = user_ts * dt * 1e9
            required_ns = needed * dt * 1e9
            result.issues.append(
                RunIssue(
                    code="excitation_window_short",
                    severity="warning",
                    title="Shorter than three excitation periods",
                    detail=(
                        f"max_timesteps={user_ts:,} covers {covered_ns:.3g} ns, "
                        f"but {required_ns:.3g} ns (three periods at "
                        f"{result.excitation_hz / 1e9:.3g} GHz) are needed. "
                        "openEMS warns that the excitation is cut off; the run "
                        "may not converge and the pattern can stay invisible."
                    ),
                    fixable=True,
                    fix_label=f"Raise max_timesteps to {recommended:,}",
                )
            )

    _check_nf2ff(project, primitives or [], result, unit, unit_m)
    return result


def _check_nf2ff(
    project: Any,
    primitives: list[dict],
    result: RunCheckResult,
    unit: str,
    unit_m: float,
) -> None:
    sim = project.sim
    nf = project.nf2ff
    mesh = project.mesh
    if not (
        bool(getattr(sim, "nf2ff_enabled", False))
        and bool(getattr(nf, "enabled", False))
    ):
        return
    if str(getattr(mesh, "coord_system", "cartesian") or "cartesian") == "cylindrical":
        return
    try:
        start = [float(v) for v in nf.start]
        stop = [float(v) for v in nf.stop]
    except (TypeError, ValueError, IndexError):
        result.issues.append(
            RunIssue(
                code="nf2ff_box_invalid",
                severity="error",
                title="NF2FF box is invalid",
                detail=(
                    "The NF2FF start/stop coordinates are missing or not "
                    "numeric. openEMS cannot record a far-field surface."
                ),
                fixable=True,
                fix_label="Fit the NF2FF box to the geometry",
            )
        )
        return
    if any(stop[i] <= start[i] for i in range(3)):
        result.issues.append(
            RunIssue(
                code="nf2ff_box_invalid",
                severity="error",
                title="NF2FF box has no volume",
                detail=(
                    f"NF2FF box {start} -> {stop} collapses on at least one "
                    "axis. The far-field cannot be recorded."
                ),
                fixable=True,
                fix_label="Fit the NF2FF box to the geometry",
            )
        )
        return

    from app.meshing.bounds import (
        nf2ff_box_clearance_units,
        nf2ff_center_offset,
    )
    from app.meshing.rules import compute_targets

    center = [float(v) for v in (getattr(nf, "center", None) or [0.0, 0.0, 0.0])]
    offset = nf2ff_center_offset(start, stop, center)
    if offset > 1e-6:
        result.issues.append(
            RunIssue(
                code="nf2ff_center_offset",
                severity="warning",
                title="NF2FF centre is off the box centre",
                detail=(
                    f"nf2ff.center differs from the box centre by {offset:.4g} "
                    f"{unit}. The far field is expanded around that point, so "
                    "an off-centre reference distorts the pattern; the run "
                    "script would snap it back to the box centre."
                ),
                fixable=True,
                fix_label="Set NF2FF centre to the box centre",
            )
        )

    clearance, face = nf2ff_box_clearance_units(primitives, start, stop)
    if math.isfinite(clearance):
        targets = compute_targets(mesh)
        lambda_min = float(targets.lambda_min_units)
        quarter = 0.25 * lambda_min
        if clearance < quarter:
            result.issues.append(
                RunIssue(
                    code="nf2ff_clearance_low",
                    severity="warning",
                    title="NF2FF box is in the reactive near field",
                    detail=(
                        f"The box is only {clearance:.4g} {unit} from the "
                        f"geometry on {face} (< lambda/4 = {quarter:.4g} "
                        f"{unit}). The reactive near field can overestimate "
                        "Prad/efficiency and distort the pattern. Use "
                        "'Fit NF2FF to Geometry' with a larger air margin, or "
                        "enable Antenna simulation mode and rebuild the mesh."
                    ),
                    fixable=False,
                )
            )


def apply_repairs(
    project: Any,
    primitives: list[dict] | None,
    result: RunCheckResult,
) -> list[str]:
    """Apply the safe, non-structural fixes and return their descriptions.

    A mesh rebuild is never triggered here: raising NrTS and centring the
    NF2FF box do not change the grid.  A low NF2FF clearance needs a larger
    domain and is therefore reported, not silently applied.
    """
    applied: list[str] = []
    codes = result.codes
    if {"max_timesteps_low", "excitation_window_short"} & codes:
        new = min(int(result.recommended_timesteps), MAX_TIMESTEPS)
        old = int(getattr(project.sim, "max_timesteps", 0) or 0)
        if new > old:
            project.sim.max_timesteps = new
            applied.append(f"max_timesteps {old:,} -> {new:,}")

    if "nf2ff_center_offset" in codes:
        from app.meshing.bounds import nf2ff_box_center

        try:
            center = nf2ff_box_center(
                [float(v) for v in project.nf2ff.start],
                [float(v) for v in project.nf2ff.stop],
            )
            old = [float(v) for v in (project.nf2ff.center or [0.0, 0.0, 0.0])]
            if any(abs(center[i] - old[i]) > 1e-12 for i in range(3)):
                project.nf2ff.center = center
                applied.append(f"NF2FF centre {old} -> {center}")
        except (TypeError, ValueError, IndexError):
            pass

    if "nf2ff_box_invalid" in codes and primitives:
        from app.meshing.bounds import nf2ff_auto_fit
        from app.meshing.rules import compute_targets

        targets = compute_targets(project.mesh)
        fitted = nf2ff_auto_fit(
            primitives,
            project.mesh,
            project.sim,
            project.boundary,
            targets,
        )
        if fitted is not None:
            start, stop = fitted
            project.nf2ff.start = [float(v) for v in start]
            project.nf2ff.stop = [float(v) for v in stop]
            project.nf2ff.center = [
                0.5 * (float(start[i]) + float(stop[i])) for i in range(3)
            ]
            project.nf2ff.box_mode = "auto"
            applied.append("NF2FF box fitted to the geometry")

    return applied


def _unit_name(unit_m: float) -> str:
    return {0.001: "mm", 1e-6: "um", 1.0: "m"}.get(
        round(float(unit_m), 12), "units"
    )


def issue_summary(result: RunCheckResult) -> str:
    """Plain-text summary for logs and message boxes."""
    if not result.issues:
        return "No problems found."
    lines = []
    for issue in result.issues:
        lines.append(f"[{issue.severity.upper()}] {issue.title}: {issue.detail}")
    return "\n".join(lines)
