"""Resonance / loaded-Q estimator tests on synthetic high-Q traces."""

from __future__ import annotations

import numpy as np

from app.postproc.resonance import estimate_resonances


def _lorentzian(f, f0: float, q: float) -> np.ndarray:
    return 1.0 / (1.0 + 1j * 2.0 * q * (f - f0) / f0)


def test_transmission_peak_q() -> None:
    f = np.linspace(2.3e9, 2.6e9, 4001)
    results = estimate_resonances(
        f, _lorentzian(f, 2.45e9, 100.0), reflection=False
    )
    assert len(results) == 1
    res = results[0]
    assert abs(res.f0_hz - 2.45e9) < 1e5  # 0.1 MHz
    assert res.loaded_q is not None
    assert abs(res.loaded_q - 100.0) < 1.0
    assert res.bandwidth_hz is not None
    assert abs(res.bandwidth_hz - 24.5e6) < 0.2e6


def test_reflection_dip_uses_accepted_power() -> None:
    f = np.linspace(2.3e9, 2.6e9, 4001)
    s11 = 1.0 - 0.9 * _lorentzian(f, 2.45e9, 100.0)
    results = estimate_resonances(f, s11, reflection=True)
    assert len(results) == 1
    res = results[0]
    assert abs(res.f0_hz - 2.45e9) < 1e5
    assert res.loaded_q is not None
    # Using |S11| +3 dB instead of accepted power would give ~1000 here.
    assert abs(res.loaded_q - 100.0) < 2.0
    assert res.level_db < -15.0


def test_noise_spike_is_ignored() -> None:
    f = np.linspace(2.3e9, 2.6e9, 4001)
    main = _lorentzian(f, 2.45e9, 100.0)
    noise = 1e-4 * _lorentzian(f, 2.55e9, 300.0)
    results = estimate_resonances(f, main + noise, reflection=False)
    assert [round(r.f0_hz / 1e9, 3) for r in results] == [2.45]


def test_high_q_cavity_reference() -> None:
    # 5 GHz, Q=5000 -> 1 MHz bandwidth; 1 kHz grid is fine enough for 3 dB.
    f = np.linspace(4.9e9, 5.1e9, 20001)
    results = estimate_resonances(
        f, _lorentzian(f, 5.0e9, 5000.0), reflection=False, prominence_db=3.0
    )
    assert len(results) == 1
    res = results[0]
    assert abs(res.f0_hz - 5.0e9) < 1e4
    assert res.loaded_q is not None
    assert abs(res.loaded_q - 5000.0) / 5000.0 < 0.02


def test_flat_trace_has_no_resonance() -> None:
    f = np.linspace(1e9, 2e9, 501)
    assert estimate_resonances(f, np.ones_like(f), reflection=False) == []
