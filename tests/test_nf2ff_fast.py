"""Fast NF2FF grid selection and result-cache fingerprint."""

from __future__ import annotations

import json
from types import SimpleNamespace

import h5py
import numpy as np

from app.models.project import NF2FFDef
from app.postproc.nf2ff import (
    _nf2ff_cache_meta,
    _nf2ff_cache_valid,
    calc_nf2ff_from_box,
    nf2ff_angular_grid,
)


def _box():
    return SimpleNamespace(
        start=[-10.0, -10.0, -10.0],
        stop=[10.0, 10.0, 10.0],
        mirror=[0] * 6,
    )


def test_many_frequencies_use_the_fast_two_degree_grid():
    nf = NF2FFDef(theta_steps=181, phi_steps=361, fast_mode=True)

    theta, phi, mode = nf2ff_angular_grid(nf, 41)

    assert mode == "fast"
    assert (theta, phi) == (91, 181)


def test_single_frequency_keeps_full_resolution():
    nf = NF2FFDef(theta_steps=181, phi_steps=361, fast_mode=True)

    theta, phi, mode = nf2ff_angular_grid(nf, 1)

    assert mode == "off"
    assert (theta, phi) == (181, 361)


def test_fast_mode_can_be_disabled():
    nf = NF2FFDef(theta_steps=181, phi_steps=361, fast_mode=False)

    theta, phi, mode = nf2ff_angular_grid(nf, 41)

    assert mode == "off"
    assert (theta, phi) == (181, 361)


def test_very_fast_uses_the_four_degree_grid():
    nf = NF2FFDef(
        theta_steps=181, phi_steps=361, fast_mode=True, fast_grid="very_fast"
    )

    theta, phi, mode = nf2ff_angular_grid(nf, 41)

    assert mode == "very_fast"
    assert (theta, phi) == (46, 91)


def test_explicit_coarse_grid_is_not_upgraded():
    nf = NF2FFDef(theta_steps=91, phi_steps=181, fast_mode=True)

    theta, phi, mode = nf2ff_angular_grid(nf, 41)

    assert mode == "off"
    assert (theta, phi) == (91, 181)


def test_cache_fingerprint_matches_and_detects_changes(tmp_path):
    sim_dir = tmp_path / "sim"
    sim_dir.mkdir()
    dump = sim_dir / "nf2ff_E_0.h5"
    dump.write_bytes(b"field-data")
    out = tmp_path / "nf2ff_result.h5"
    nf = NF2FFDef(
        theta_steps=181,
        phi_steps=361,
        fast_mode=True,
        center=[0.0, 0.0, 5.0],
    )

    meta = _nf2ff_cache_meta(
        sim_dir, out, [1e9, 2e9], 91, 181, nf, _box()
    )
    meta_path = tmp_path / "nf2ff_result.meta.json"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    assert _nf2ff_cache_valid(meta_path, meta)

    changed_center = dict(meta)
    changed_center["center"] = [0.0, 0.0, 6.0]
    assert not _nf2ff_cache_valid(meta_path, changed_center)

    changed_files = json.loads(json.dumps(meta))
    changed_files["files"]["nf2ff_E_0.h5"][0] += 1
    assert not _nf2ff_cache_valid(meta_path, changed_files)


def test_calc_nf2ff_uses_the_fast_grid(tmp_path):
    seen = {}

    class _Box:
        start = [-10.0, -10.0, -10.0]
        stop = [10.0, 10.0, 10.0]
        mirror = [0] * 6

        def CalcNF2FF(self, sim_path, freqs, theta, phi, **kwargs):
            seen["grid"] = (len(theta), len(phi))
            return SimpleNamespace(
                Prad=[1.0] * len(freqs),
                Dmax=[1.0] * len(freqs),
                P_rad=np.ones((len(freqs), len(theta), len(phi))),
                theta=np.deg2rad(theta),
                phi=np.deg2rad(phi),
                r=1.0,
                freq=np.asarray(freqs),
            )

    sim = tmp_path / "sim"
    sim.mkdir()
    with h5py.File(sim / "nf2ff_E_0.h5", "w"):
        pass
    nf = NF2FFDef(theta_steps=181, phi_steps=361, fast_mode=True)

    calc_nf2ff_from_box(
        sim,
        _Box(),
        [1e9 + i * 1e7 for i in range(9)],
        nf,
        tmp_path / "nf2ff",
    )

    assert seen["grid"] == (91, 181)


def test_matching_cache_skips_the_transform(tmp_path, monkeypatch):
    import app.postproc.nf2ff as nfmod

    sim = tmp_path / "sim"
    sim.mkdir()
    with h5py.File(sim / "nf2ff_E_0.h5", "w"):
        pass
    out_dir = tmp_path / "nf2ff"
    out_dir.mkdir()
    out_file = out_dir / "nf2ff_result.h5"
    out_file.write_bytes(b"cached-result")
    nf = NF2FFDef(theta_steps=181, phi_steps=361, fast_mode=False)
    box = _box()
    freqs = [1e9]
    meta = nfmod._nf2ff_cache_meta(
        sim, out_file, freqs, 181, 361, nf, box
    )
    (out_dir / nfmod._NF2FF_META).write_text(
        json.dumps(meta), encoding="utf-8"
    )

    cached = SimpleNamespace(
        Prad=[1.0],
        Dmax=[1.0],
        P_rad=np.ones((1, 181, 361)),
        theta=np.deg2rad(np.linspace(0.0, 180.0, 181)),
        phi=np.deg2rad(np.linspace(0.0, 360.0, 361)),
        r=1.0,
        freq=np.asarray(freqs),
    )
    monkeypatch.setattr(
        "openEMS.nf2ff.nf2ff_results", lambda _path: cached
    )

    class _NoTransform:
        start = box.start
        stop = box.stop
        mirror = box.mirror

        def CalcNF2FF(self, *args, **kwargs):
            raise AssertionError("cached result must not be recomputed")

    result = calc_nf2ff_from_box(
        sim, _NoTransform(), freqs, nf, out_dir, reuse_cached=True
    )

    assert result["out_file"] == str(out_file)
