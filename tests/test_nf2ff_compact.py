"""Compact NF2FF JSON + NPZ sidecar round-trip."""

from __future__ import annotations

import json

import numpy as np

from app.postproc.nf2ff import export_nf2ff_json, load_nf2ff_json
from app.postproc import polarization


def _result():
    nf, nth, nph = 2, 3, 4
    d = np.arange(nf * nth * nph, dtype=float).reshape(nf, nth, nph)
    gain = d - 1.0
    p_rad = np.ones((nf, nth, nph), dtype=float)
    e = [
        np.full((nth, nph), 1.0 + 0.5j, dtype=complex)
        for _ in range(nf)
    ]
    return {
        "frequencies": [1e9, 2e9],
        "theta_deg": np.linspace(0.0, 180.0, nth),
        "phi_deg": np.linspace(0.0, 360.0, nph),
        "Prad": [1.0, 0.9],
        "Dmax": [10.0, 9.5],
        "efficiency": [0.8, 0.75],
        "D_dBi": d,
        "gain_dBi": gain,
        "P_rad": p_rad,
        "E_theta": e,
        "E_phi": [a * 0.5 for a in e],
        "E_norm": [np.abs(a) for a in e],
    }


def test_compact_export_writes_small_json_and_npz(tmp_path):
    path = export_nf2ff_json(_result(), tmp_path)
    payload = json.loads(path.read_text(encoding="utf-8"))

    assert payload["data_format"] == "visualopenems-nf2ff-npz-v1"
    assert payload["data_file"] == "nf2ff_data.npz"
    assert (tmp_path / "nf2ff_data.npz").is_file()
    assert "D_dBi" not in payload
    assert "E_theta" not in payload
    assert path.stat().st_size < 2000


def test_loader_reads_compact_arrays_and_fields(tmp_path):
    path = export_nf2ff_json(_result(), tmp_path)
    data = load_nf2ff_json(path)

    assert data["D_dBi"].shape == (2, 3, 4)
    assert data["gain_dBi"].shape == (2, 3, 4)
    assert data["P_rad"].shape == (2, 3, 4)
    assert data["E_theta"].shape == (2, 3, 4)
    assert np.allclose(data["D_dBi"][1, 2, 3], 23.0)

    e_theta, e_phi, theta, phi, d_dbi = polarization.fields(
        data["raw"], 1
    )
    assert e_theta.shape == (3, 4)
    assert e_phi.shape == (3, 4)
    assert theta.shape == (3,)
    assert phi.shape == (4,)
    assert d_dbi.shape == (3, 4)


def test_legacy_json_still_loads(tmp_path):
    payload = {
        "frequencies": [1e9],
        "theta_deg": [0.0, 90.0, 180.0],
        "phi_deg": [0.0, 90.0, 180.0, 270.0],
        "D_dBi": [[[1.0, 2.0, 3.0, 4.0]] * 3],
        "gain_dBi": [[[1.0, 2.0, 3.0, 4.0]] * 3],
        "E_theta": [{"real": [[1.0] * 4] * 3, "imag": [[0.0] * 4] * 3}],
        "E_phi": [{"real": [[1.0] * 4] * 3, "imag": [[0.0] * 4] * 3}],
    }
    path = tmp_path / "nf2ff.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    data = load_nf2ff_json(path)
    assert data["D_dBi"].shape == (1, 3, 4)
    e_theta, _e_phi, _theta, _phi, _d = polarization.fields(data["raw"], 0)
    assert e_theta.shape == (3, 4)
