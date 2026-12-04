"""Resonance / loaded-Q estimation from S-parameter traces.

This is the GUI counterpart of the P0 ``resonance`` estimator (openEMS#487):
conservative, reproducible and based only on the measured frequency grid.  It
does not invent a circle fit; it reports the 3-dB bandwidth when both flanks are
inside the sweep and leaves Q empty otherwise.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Resonance:
    """One detected resonance on a selected S-parameter trace."""

    f0_hz: float
    level_db: float
    kind: str  # "min" (reflection) or "max" (transmission)
    prominence_db: float
    bandwidth_hz: float | None = None
    loaded_q: float | None = None
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "f0_hz": self.f0_hz,
            "level_db": self.level_db,
            "kind": self.kind,
            "prominence_db": self.prominence_db,
            "bandwidth_hz": self.bandwidth_hz,
            "loaded_q": self.loaded_q,
            "note": self.note,
        }


def _parabolic_vertex(
    f0: float, y0: float, f1: float, y1: float, f2: float, y2: float
) -> float:
    """Vertex of the parabola through three samples (fallback: middle)."""
    denom = (f0 - f1) * (f0 - f2) * (f1 - f2)
    if denom == 0.0:
        return f1
    a = (f2 * (y1 - y0) + f1 * (y0 - y2) + f0 * (y2 - y1)) / denom
    b = (
        f2 * f2 * (y0 - y1)
        + f1 * f1 * (y2 - y0)
        + f0 * f0 * (y1 - y2)
    ) / denom
    if a == 0.0:
        return f1
    vertex = -b / (2.0 * a)
    return min(max(vertex, min(f0, f2)), max(f0, f2))


def _crossing(
    freqs: np.ndarray,
    response_db: np.ndarray,
    center: int,
    step: int,
    level: float,
) -> float | None:
    """First -3 dB crossing walking from ``center`` in ``step`` direction."""
    i = center
    while 0 <= i + step < len(freqs):
        j = i + step
        a, b = float(response_db[i]), float(response_db[j])
        if not (np.isfinite(a) and np.isfinite(b)):
            i = j
            continue
        if a <= level:
            t = 0.0 if b == a else (level - a) / (b - a)
            return float(freqs[i] + t * (freqs[j] - freqs[i]))
        i = j
    return None


def estimate_resonances(
    freq,
    values,
    *,
    reflection: bool,
    threshold_db: float = 3.0,
    prominence_db: float = 3.0,
    dynamic_range_db: float = 30.0,
    max_count: int = 12,
) -> list[Resonance]:
    """Find resonances and loaded Q on a measured S-parameter trace.

    ``reflection=True`` uses the |Sii| minimum (return-loss dip) and the
    accepted power ``1 - |Sii|²`` for the -3 dB points; ``reflection=False``
    uses the |Sij| maximum (transmission peak) and a -3 dB level.  The loaded Q
    is ``f0 / (f_high - f_low)``.  Peaks closer than ``prominence_db`` to their
    surroundings are ignored; transmission peaks more than
    ``dynamic_range_db`` below the strongest peak, and reflection dips shallower
    than 3 dB return loss, are treated as noise.
    """
    from scipy.signal import find_peaks

    f = np.asarray(freq, dtype=float).ravel()
    s = np.asarray(values, dtype=complex).ravel()
    if f.size != s.size or f.size < 5:
        return []
    mask = np.isfinite(f) & np.isfinite(s)
    if int(mask.sum()) < 5:
        return []
    f = f[mask]
    s = s[mask]
    order = np.argsort(f)
    f = f[order]
    s = s[order]
    if np.any(np.diff(f) <= 0):
        # Duplicate/unsorted frequency rows: keep the first of each frequency.
        unique, idx = np.unique(f, return_index=True)
        f, s = f[idx], s[idx]

    mag = np.abs(s)
    trace_db = 20.0 * np.log10(np.maximum(mag, 1e-15))
    if reflection:
        # One-port loaded Q is the -3 dB bandwidth of the power accepted by
        # the resonator: P = 1 - |Sii|².  Using |Sii| +3 dB instead would give
        # a wildly optimistic Q for a deep match (e.g. 100 -> ~1000).
        response = np.clip(1.0 - mag * mag, 1e-15, None)
        work = 10.0 * np.log10(response)
    else:
        response = np.maximum(mag * mag, 1e-15)
        work = 10.0 * np.log10(response)
    if not np.any(np.isfinite(work)):
        return []
    if float(np.nanmax(work) - np.nanmin(work)) < float(prominence_db):
        return []  # flat trace: no meaningful resonance

    peaks, props = find_peaks(work, prominence=float(prominence_db))
    peaks = [int(i) for i in np.asarray(peaks, dtype=int).ravel()]
    prom = [float(v) for v in np.asarray(props.get("prominences", [])).ravel()]

    # Always include the global extremum (a resonance at the sweep edge or one
    # that find_peaks skipped); it may still yield f0 without Q.
    global_i = int(np.nanargmax(work))
    if global_i not in peaks:
        peaks.append(global_i)
        prom.append(float("nan"))
    order_i = np.argsort([f[i] for i in peaks])
    peaks = [peaks[k] for k in order_i]
    prom = [prom[k] for k in order_i]

    # Reject numerical noise: transmission peaks far below the strongest peak,
    # and reflection "dips" that are not even 3 dB return loss.
    floor_db = float(work[global_i]) - float(dynamic_range_db)
    kept_peaks: list[int] = []
    kept_prom: list[float] = []
    for i, p in zip(peaks, prom):
        if reflection and float(trace_db[i]) > -3.0:
            continue
        if not reflection and float(work[i]) < floor_db:
            continue
        kept_peaks.append(i)
        kept_prom.append(p)
    peaks, prom = kept_peaks, kept_prom
    if not peaks:
        return []

    out: list[Resonance] = []
    for pos, i in enumerate(peaks):
        if not (0 <= i < len(f)):
            continue
        if 0 < i < len(f) - 1:
            f0 = _parabolic_vertex(
                float(f[i - 1]),
                float(work[i - 1]),
                float(f[i]),
                float(work[i]),
                float(f[i + 1]),
                float(work[i + 1]),
            )
        else:
            f0 = float(f[i])
        level = float(work[i] - threshold_db)
        left = _crossing(f, work, i, -1, level)
        right = _crossing(f, work, i, 1, level)
        bandwidth = None
        q = None
        note = ""
        if left is None or right is None or right <= left:
            note = "3-dB flanks not both inside this sweep; Q not calculated"
        else:
            bandwidth = float(right - left)
            if f0 > 0 and bandwidth > 0:
                q = float(f0 / bandwidth)
        out.append(
            Resonance(
                f0_hz=float(f0),
                level_db=float(trace_db[i]),
                kind="min" if reflection else "max",
                prominence_db=float(prom[pos]),
                bandwidth_hz=bandwidth,
                loaded_q=q,
                note=note,
            )
        )
        if len(out) >= max(1, int(max_count)):
            break
    return out


def q_summary(resonances: list[Resonance]) -> str:
    """One-line summary for the log / dialog header."""
    if not resonances:
        return "No resonance found"
    parts = []
    for r in resonances[:4]:
        q = f"Q={r.loaded_q:.1f}" if r.loaded_q is not None else "Q=?"
        parts.append(f"{r.f0_hz / 1e9:.6g} GHz ({q})")
    more = "" if len(resonances) <= 4 else f" +{len(resonances) - 4} more"
    return "Resonances: " + ", ".join(parts) + more
