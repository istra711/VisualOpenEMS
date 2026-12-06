"""Detect the selected openEMS engine and point at a faster 0.37 install.

Path-based only: nothing here starts an external Python or changes a project.
The exact versions are verified by ``MainWindow._check_simulation_environment``.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class EngineInstall:
    """A usable openEMS installation (root + Python interpreter)."""

    root: Path
    python: Path

    @property
    def label(self) -> str:
        return "openEMS 0.37"


@dataclass(frozen=True)
class EngineState:
    """What the current GUI settings use, and whether 0.37 is available."""

    active_kind: str  # "0.37" | "0.36" | "unknown"
    active_label: str
    install_037: EngineInstall | None

    @property
    def recommended(self) -> bool:
        return self.active_kind == "0.37"

    @property
    def can_switch(self) -> bool:
        return self.install_037 is not None and self.active_kind != "0.37"

    def recommendation(self) -> str:
        if self.active_kind == "0.37":
            return (
                "openEMS 0.37 is active and is the recommended engine "
                "(1.7–2.1× faster in the patch/Wilkinson/Hairpin benchmarks)."
            )
        if self.install_037 is not None:
            return (
                f"openEMS 0.37 is available at {self.install_037.root} and is "
                "recommended: 1.7–2.1× faster in the patch/Wilkinson/Hairpin "
                "benchmarks, with S-parameters within the mesh resolution. "
                "openEMS 0.0.36 remains the fallback."
            )
        return (
            "openEMS 0.0.36 is active. No 0.37 installation was found; "
            "0.0.36 remains fully supported."
        )


def _norm(value: str | Path | None) -> Path | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return Path(text).expanduser()
    except (OSError, ValueError):
        return None


def active_kind(openems_root: str | Path | None, simulation_python: str | Path | None) -> str:
    """Classify the selected paths as 0.37, 0.36 or unknown."""
    text = f"{openems_root or ''} {simulation_python or ''}".lower()
    if "0.37" in text or "venv313" in text:
        return "0.37"
    if "0.36" in text or "wpy64-31150" in text:
        return "0.36"
    root = _norm(openems_root)
    if root is not None and root.name.lower() == "openems":
        return "0.36"
    return "unknown"


def active_label(kind: str) -> str:
    return {
        "0.37": "openEMS 0.37 (recommended)",
        "0.36": "openEMS 0.0.36 (fallback)",
        "unknown": "openEMS (version not detected)",
    }.get(str(kind), "openEMS (version not detected)")


def _python_candidates(root: Path) -> list[Path]:
    return [
        root / "venv313" / "Scripts" / "python.exe",
        root / "venv" / "Scripts" / "python.exe",
        root / "Scripts" / "python.exe",
        root / "venv313" / "bin" / "python",
        root / "venv" / "bin" / "python",
        root / ".venv" / "bin" / "python",
        root / "bin" / "python3",
        root / "bin" / "python",
        root / "python.exe",
    ]


def _looks_like_openems(root: Path) -> bool:
    try:
        if (root / "python" / "openEMS").is_dir() or (
            root / "openEMS.dll"
        ).is_file():
            return True
        if (root / "bin" / "openEMS").is_file():
            return True
        for lib_dir in (root / "lib", root / "lib64"):
            if any(lib_dir.glob("libopenEMS.so*")):
                return True
    except OSError:
        return False
    return False


def candidate_roots(near_root: str | Path | None = None) -> list[Path]:
    """Known/sibling 0.37 roots, de-duplicated and in priority order."""
    out: list[Path] = []

    def add(path: Path | None) -> None:
        if path is None:
            return
        try:
            key = str(path.resolve()).lower()
        except OSError:
            key = str(path).lower()
        if key not in {str(p).lower() for p in out}:
            out.append(path)

    env = os.environ.get("OPENEMS_037_ROOT")
    if env:
        add(Path(env))
    near = _norm(near_root)
    if near is not None:
        base = near if near.is_dir() else near.parent
        add(base / "openEMS-0.37")
        add(base / "openEMS_0.37")
        add(base.parent / "openEMS-0.37")
        add(base.parent / "openEMS_0.37")
        add(base)
    if sys.platform == "win32":
        add(Path(r"C:\openEMS-0.37"))
        add(Path(r"C:\openEMS_0.37"))
        add(Path(r"C:\openEMS-0.37.0"))
    add(Path.home() / "openEMS-0.37")
    return out


def find_openems_037(
    near_root: str | Path | None = None,
) -> EngineInstall | None:
    """First valid 0.37 installation (root + venv Python), or ``None``."""
    for root in candidate_roots(near_root):
        if not root.is_dir() or not _looks_like_openems(root):
            continue
        for python in _python_candidates(root):
            if python.is_file():
                return EngineInstall(root=root, python=python)
    return None


def engine_state(
    openems_root: str | Path | None,
    simulation_python: str | Path | None,
    *,
    near_root: str | Path | None = None,
) -> EngineState:
    kind = active_kind(openems_root, simulation_python)
    near = near_root if near_root is not None else openems_root
    return EngineState(
        active_kind=kind,
        active_label=active_label(kind),
        install_037=find_openems_037(near),
    )
