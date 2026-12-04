"""Path-based engine detection (no Qt, no external Python)."""

from __future__ import annotations

from pathlib import Path

from app.simulation.engine import (
    active_kind,
    active_label,
    engine_state,
    find_openems_037,
)


def test_active_kind_from_paths() -> None:
    assert active_kind(r"C:\openEMS-0.37", r"C:\openEMS-0.37\venv313\Scripts\python.exe") == "0.37"
    assert active_kind(r"C:\openEMS", r"C:\Python\WPy64-31150\python-3.11.5.amd64\python.exe") == "0.36"
    assert active_kind("", "") == "unknown"


def test_detects_openems_037_root(tmp_path: Path) -> None:
    root = tmp_path / "openEMS-0.37"
    (root / "python" / "openEMS").mkdir(parents=True)
    python = root / "venv313" / "Scripts" / "python.exe"
    python.parent.mkdir(parents=True)
    python.write_bytes(b"")

    install = find_openems_037(tmp_path / "openEMS")
    assert install is not None
    assert install.root == root
    assert install.python == python

    state = engine_state(
        str(tmp_path / "openEMS"),
        str(tmp_path / "python.exe"),
        near_root=str(tmp_path / "openEMS"),
    )
    assert state.active_kind == "0.36"
    assert state.install_037 is not None
    assert state.can_switch is True
    assert "recommended" in state.recommendation().lower()


def test_active_037_is_recommended() -> None:
    state = engine_state(
        r"C:\openEMS-0.37",
        r"C:\openEMS-0.37\venv313\Scripts\python.exe",
    )
    assert state.active_kind == "0.37"
    assert state.active_label == active_label("0.37")
    assert state.recommended is True
    assert state.can_switch is False
