"""Verify required Python packages and openEMS integration paths."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))


def _existing(path: str | Path | None, label: str) -> Path:
    text = str(path or "").strip()
    candidate = Path(text) if text else Path("")
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(f"{label} not found: {text or '(empty)'}")


def _freecad_cmd() -> Path:
    from app.settings import AppSettings

    settings = AppSettings.load()
    try:
        return _existing(settings.freecad_cmd, "FreeCADCmd")
    except FileNotFoundError:
        pass
    for name in ("FreeCADCmd", "freecadcmd", "FreeCADCmd.exe", "freecadcmd.exe"):
        found = shutil.which(name)
        if found:
            return Path(found)
    raise FileNotFoundError(
        "FreeCADCmd not found (optional; set it in Settings -> Paths)"
    )


def _openems_binary() -> Path:
    """The C++ openEMS executable (not the Python module)."""
    from app.settings import AppSettings

    root = Path(str(AppSettings.load().openems_root or "").strip() or ".")
    candidates = [
        root / "bin" / "openEMS",
        root / "openEMS",
        root / "openEMS.exe",
        root / "bin" / "openEMS.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    found = shutil.which("openEMS") or shutil.which("openEMS.exe")
    if found:
        return Path(found)
    raise FileNotFoundError(
        "openEMS executable not found (optional for the Python bindings)"
    )


def _simulation_python() -> str:
    """The configured simulation interpreter must import openEMS/CSXCAD."""
    from app.platform_tools import native_library_env
    from app.settings import AppSettings

    settings = AppSettings.load()
    python = _existing(settings.simulation_python, "Simulation Python")
    probe = (
        "import openEMS, CSXCAD; "
        "print(openEMS.__file__); print(CSXCAD.__file__)"
    )
    proc = subprocess.run(
        [str(python), "-c", probe],
        capture_output=True,
        text=True,
        timeout=30,
        env=native_library_env(settings.openems_root),
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise RuntimeError(
            f"{python} cannot import openEMS/CSXCAD"
            + (f": {detail[-1]}" if detail else "")
        )
    paths = [line for line in (proc.stdout or "").splitlines() if line.strip()]
    return f"{python} -> {paths[0] if paths else 'openEMS/CSXCAD OK'}"


def main() -> int:
    checks: list[tuple[str, bool, str, bool]] = []

    def check(label: str, fn, *, optional: bool = False) -> None:
        try:
            info = fn()
            checks.append((label, True, str(info), optional))
        except Exception as exc:  # noqa: BLE001 - report, do not abort
            checks.append((label, False, str(exc), optional))

    check("Python", lambda: f"{sys.version.split()[0]} ({sys.executable})")
    check("openEMS", lambda: __import__("openEMS").__file__)
    check("CSXCAD", lambda: __import__("CSXCAD").__file__)
    check("easyMesh.GenerateMesh", lambda: __import__("easyMesh").GenerateMesh)
    check("openEMS.nf2ff", lambda: __import__("openEMS.nf2ff", fromlist=["nf2ff"]).nf2ff)
    check("PySide6", lambda: __import__("PySide6").__version__)
    check("h5py", lambda: __import__("h5py").__version__)
    check("numpy", lambda: __import__("numpy").__version__)
    check("matplotlib", lambda: __import__("matplotlib").__version__)
    check("scipy", lambda: __import__("scipy").__version__)
    check("skrf", lambda: __import__("skrf").__version__)

    # External tools are optional for the GUI itself: report them as warnings
    # instead of failing the whole check on a machine without FreeCAD.
    check("FreeCADCmd", _freecad_cmd, optional=True)
    check("openEMS executable", _openems_binary, optional=True)
    check("Simulation Python", _simulation_python, optional=True)

    # import app modules
    def app_modules() -> str:
        from app.models.project import Project
        from app.meshing.rules import compute_targets
        from app.meshing.validators import validate_mesh
        from app.csxcad_builder.primitives import patch_antenna_primitives
        from app.simulation.script_gen import generate_run_script
        from app.postproc import sparams, fields, nf2ff

        return "app modules importable"

    check("app modules", app_modules)

    failed = 0
    warnings = 0
    print("=== VisualopenEMS - environment check ===")
    for label, ok, info, optional in checks:
        if ok:
            status = "OK  "
        elif optional:
            status = "WARN"
            warnings += 1
        else:
            status = "FAIL"
            failed += 1
        print(f"[{status}] {label}: {info}")

    if failed:
        print(f"=== Result: {failed} failure(s), {warnings} warning(s) ===")
        return 1
    print(f"=== Result: PASS ({warnings} warning(s)) ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
