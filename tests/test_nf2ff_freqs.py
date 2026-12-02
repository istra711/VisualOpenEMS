"""Pure tests: NF2FF evaluation frequency resolution + frequency list parsing."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.models.project import Project
from app.postproc.nf2ff import (
    accepted_power_from_ports,
    efficiency_is_implausible,
    parse_freq_list,
    resolve_eval_frequencies,
)


def test_parse_freq_list_units() -> None:
    assert parse_freq_list("2.4 GHz, 2.45 GHz, 2500 MHz") == [2.4e9, 2.45e9, 2.5e9]
    assert parse_freq_list("2.45GHz") == [2.45e9]  # no space before unit
    assert parse_freq_list("2.4e9 2.5e9") == [2.4e9, 2.5e9]  # space-separated
    assert parse_freq_list("2.4e9; 500 kHz; 1 Hz") == [2.4e9, 5e5, 1.0]
    assert parse_freq_list("abc2.4") == []  # junk before number -> reject
    assert parse_freq_list("-3, 0") == []  # non-positive dropped
    assert parse_freq_list("2.5 XX") == []  # unknown unit dropped
    assert parse_freq_list("") == []


def test_resolve_auto_uses_s11_min() -> None:
    p = Project.new_default("t")
    p.nf2ff.freq_mode = "auto"
    s_table = {"freq": [1e9, 2e9, 3e9], "S11": [0.9, 0.1, 0.5]}
    assert resolve_eval_frequencies(p, s_table) == [2e9]


def test_resolve_auto_fallback_target() -> None:
    p = Project.new_default("t")
    p.mesh.target_frequency = 2.45e9
    assert resolve_eval_frequencies(p, None) == [2.45e9]
    # nan-safe: no finite S11 -> keep fallback
    s_table = {"freq": [2e9], "S11": [float("nan")]}
    assert resolve_eval_frequencies(p, s_table) == [2.45e9]


def test_resolve_count_linspace_mesh_range() -> None:
    p = Project.new_default("t")
    p.mesh.start_frequency = 2.0e9
    p.mesh.stop_frequency = 2.8e9
    p.nf2ff.freq_mode = "count"
    p.nf2ff.freq_count = 5
    f = resolve_eval_frequencies(p, None)
    assert len(f) == 5
    assert abs(f[0] - 2.0e9) < 1e-6
    assert abs(f[2] - 2.4e9) < 1e-6
    assert abs(f[-1] - 2.8e9) < 1e-6


def test_resolve_count_one_point_is_target() -> None:
    p = Project.new_default("t")
    p.mesh.start_frequency = 2.0e9
    p.mesh.stop_frequency = 2.8e9
    p.mesh.target_frequency = 2.45e9
    p.nf2ff.freq_mode = "count"
    p.nf2ff.freq_count = 1
    assert resolve_eval_frequencies(p, None) == [2.45e9]


def test_resolve_list_and_empty_fallback() -> None:
    p = Project.new_default("t")
    p.nf2ff.freq_mode = "list"
    p.nf2ff.frequencies = [2.4e9, 2.5e9]
    assert resolve_eval_frequencies(p, None) == [2.4e9, 2.5e9]
    # empty list falls back to auto (target frequency)
    p.nf2ff.frequencies = []
    p.mesh.target_frequency = 2.3e9
    assert resolve_eval_frequencies(p, None) == [2.3e9]


def test_accepted_power_uses_port_object_and_interpolates() -> None:
    class _Port:
        excite_port = True

    class _PObj:
        P_acc = [1.0, 2.0, 3.0]

    freqs = [1e9, 2e9, 3e9]
    assert accepted_power_from_ports([(_Port(), _PObj())], freqs) == [1.0, 2.0, 3.0]
    assert accepted_power_from_ports(
        [(_Port(), _PObj())], freqs, [1.5e9, 2.5e9]
    ) == [1.5, 2.5]
    assert accepted_power_from_ports([], freqs) is None


def test_export_hides_untrusted_gain_and_keeps_directivity(tmp_path) -> None:
    import json

    from app.postproc.nf2ff import export_nf2ff_json

    result = {
        "frequencies": [2.45e9],
        "Prad": [5.0e-24],
        "Dmax": [16.75],
        "efficiency": [None],
        "efficiency_raw": [2.07],
        "efficiency_warning": True,
        "normalization_warning": "Prad > P_acc",
        "D_dBi": [[[16.75]]],
        "gain_dBi": None,
        "gain_dBi_raw": [[[19.9]]],
        "P_rad": [[[1.0]]],
    }
    path = export_nf2ff_json(result, tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["gain_dBi"] is None
    assert data["efficiency"] == [None]
    assert data["efficiency_raw"] == [2.07]
    assert data["efficiency_warning"] is True
    assert data["normalization_warning"] == "Prad > P_acc"
    assert data["Dmax_dBi"] == [16.75]


def test_efficiency_is_implausible_flags_prad_above_accepted_power() -> None:
    assert efficiency_is_implausible([0.7, 1.0]) is False
    assert efficiency_is_implausible([0.7, 1.05]) is False
    assert efficiency_is_implausible([0.7, 2.07]) is True
    assert efficiency_is_implausible([None, float("nan")]) is False
    assert efficiency_is_implausible(None) is False


def test_roundtrip_new_fields_in_project_json() -> None:
    import json

    p = Project.new_default("t")
    p.nf2ff.freq_mode = "count"
    p.nf2ff.freq_count = 21
    p2 = Project.from_dict(json.loads(json.dumps(p.to_dict())))
    assert p2.nf2ff.freq_mode == "count"
    assert p2.nf2ff.freq_count == 21
    # old project JSON without the new keys -> defaults
    d = p.to_dict()
    del d["nf2ff"]["freq_mode"]
    del d["nf2ff"]["freq_count"]
    p3 = Project.from_dict(d)
    assert p3.nf2ff.freq_mode == "auto"
    assert p3.nf2ff.freq_count == 11


if __name__ == "__main__":
    for fn in (
        test_parse_freq_list_units,
        test_resolve_auto_uses_s11_min,
        test_resolve_auto_fallback_target,
        test_resolve_count_linspace_mesh_range,
        test_resolve_count_one_point_is_target,
        test_resolve_list_and_empty_fallback,
        test_roundtrip_new_fields_in_project_json,
    ):
        fn()
        print("OK", fn.__name__)
