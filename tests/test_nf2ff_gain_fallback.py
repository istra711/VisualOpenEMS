"""All-NaN gain (efficiency > 1.05) must fall back to directivity.

The user's 2.45 GHz monopole run stored ``gain_dBi`` as an all-NaN array
(every frequency masked) while directivity stayed valid.  The summary plot
used to call ``nanmin``/``nanmax`` on that slice and logged "All-NaN slice"
warnings.  This pins the directivity fallback for a fully masked and for a
mixed (some frequencies masked) result.

The interactive viewer fallback (3D/progress plots and the info hint) lives in
``tests/antenna_viewer_smoke.py``: importing PySide6 under pytest crashes this
environment (see ``test_mesh_viewer_polygon.py``).
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np

from app.postproc.nf2ff import load_nf2ff_json, plot_nf2ff


def _pattern_payload(*, finite_gain_freqs: tuple[int, ...] = ()) -> dict:
    """Legacy inline-JSON result; gain is NaN unless the index is listed."""
    theta = np.linspace(0.0, 180.0, 91)
    phi = np.linspace(0.0, 360.0, 181)
    th = np.deg2rad(theta)[:, None]
    pattern = np.sin(th) ** 2
    pattern = pattern / float(pattern.max())
    d_dbi = 10.0 * np.log10(np.maximum(4.0 * np.pi * pattern, 1e-6))

    freqs = [2.40e9, 2.45e9]
    n = len(freqs)
    d3 = np.stack([d_dbi - 0.5 * i for i in range(n)])
    gain3 = np.full_like(d3, np.nan)
    for i in finite_gain_freqs:
        gain3[i] = d3[i] - 1.0  # eta = 0.79

    return {
        "frequencies": freqs,
        "theta_deg": theta.tolist(),
        "phi_deg": phi.tolist(),
        "Prad": [8.92651110260798e-24] * n,
        "Dmax_dBi": [float(np.nanmax(d3[i])) for i in range(n)],
        "efficiency": [
            0.79 if i in finite_gain_freqs else 1.3559704287032028
            for i in range(n)
        ],
        "efficiency_raw": [1.3559704287032028] * n,
        "efficiency_warning": True,
        "normalization_warning": "Prad > P_acc",
        "D_dBi": [a.tolist() for a in d3],
        # Legacy files keep the masked array as NaN instead of None.
        "gain_dBi": [a.tolist() for a in gain3],
        "gain_dBi_raw": [a.tolist() for a in gain3],
    }


def _all_nan_warnings(caught) -> list[str]:
    return [
        str(w.message)
        for w in caught
        if issubclass(w.category, RuntimeWarning) and "All-NaN" in str(w.message)
    ]


def _plot(tmp_path: Path, payload: dict):
    path = tmp_path / "nf2ff.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    data = load_nf2ff_json(path)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        out = plot_nf2ff(data, tmp_path)
    return data, out, caught


def test_summary_plot_uses_directivity_when_gain_is_all_nan(tmp_path) -> None:
    data, out, caught = _plot(tmp_path, _pattern_payload())

    assert data["gain_dBi"] is not None
    assert not np.any(np.isfinite(data["gain_dBi"]))
    assert not _all_nan_warnings(caught), _all_nan_warnings(caught)
    assert out.is_file() and out.stat().st_size > 0


def test_summary_plot_uses_the_finite_frequency_of_mixed_gain(tmp_path) -> None:
    data, out, caught = _plot(
        tmp_path, _pattern_payload(finite_gain_freqs=(1,))
    )

    assert np.isfinite(data["gain_dBi"][1]).any()
    assert not np.isfinite(data["gain_dBi"][0]).any()
    assert not _all_nan_warnings(caught), _all_nan_warnings(caught)
    assert out.is_file() and out.stat().st_size > 0
