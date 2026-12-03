"""S-parameter loading: format fallback and foreign-file rejection."""

from __future__ import annotations

import json

import numpy as np
import pytest

from app.postproc.sparams import (
    _looks_like_sparams,
    load_network_from_path,
    load_network_with_source,
)

TOUCHSTONE = "# Hz S RI R 50\n1e9 0.5 0.1\n2e9 0.4 0.2\n"


def _write_json(path):
    path.write_text(
        json.dumps(
            {
                "freq": [1e9, 2e9],
                "z0": 50.0,
                "S11": {"real": [0.5, 0.4], "imag": [0.1, 0.2]},
            }
        ),
        encoding="utf-8",
    )


def test_touchstone_wins_when_readable(tmp_path):
    touch = tmp_path / "sparams.s1p"
    touch.write_text(TOUCHSTONE, encoding="utf-8")
    _write_json(tmp_path / "sparams.json")

    network, used = load_network_with_source(touch)

    assert used == touch
    assert network.nports == 1
    assert len(network.f) == 2


def test_broken_touchstone_falls_back_to_the_json(tmp_path):
    touch = tmp_path / "sparams.s1p"
    # A PNG picked up by a stale result pointer must not reach skrf/PIL.
    touch.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    _write_json(tmp_path / "sparams.json")

    network, used = load_network_with_source(touch)

    assert used.name == "sparams.json"
    assert network.nports == 1
    assert np.allclose(network.s[:, 0, 0], [0.5 + 0.1j, 0.4 + 0.2j])


def test_truncated_touchstone_falls_back_to_the_json(tmp_path):
    touch = tmp_path / "sparams.s1p"
    touch.write_text("# Hz S RI R 50\n1e9 0.5 0.1\n2e9", encoding="utf-8")
    _write_json(tmp_path / "sparams.json")

    _network, used = load_network_with_source(touch)

    assert used.name == "sparams.json"


def test_foreign_binary_is_rejected_with_the_path_in_the_error(tmp_path):
    touch = tmp_path / "sparams.s1p"
    touch.write_bytes(b"\x1f\x8b\x08\x00garbage")
    assert not _looks_like_sparams(touch)

    with pytest.raises(Exception) as info:
        load_network_with_source(touch)

    message = str(info.value)
    assert "sparams.s1p" in message
    assert "not a Touchstone/JSON" in message


def test_missing_file_still_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_network_from_path(tmp_path / "missing.s1p")
