"""Filesystem locations: repository root in dev, bundle dir when frozen.

When frozen with PyInstaller, ``sys._MEIPASS`` is the extraction directory of
the onefile bundle (or the ``_internal`` dir of an onedir build). It contains
the bundled *source* copies of ``app/``, ``third_party/easyMesh4openEMS/``,
``examples/`` and ``docs/`` — real files on disk, so:

  * the external simulation Python can import ``app.*`` via PYTHONPATH /
    the APP_ROOT baked into generated ``project_run.py`` scripts, and
  * FreeCADCmd can run ``examples/freecad_export_for_openems.py``.

The extraction dir only exists while the frozen process runs; the GUI always
regenerates ``project_run.py`` (fresh APP_ROOT) before each Run, so this is
fine for the normal workflow.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path


def is_frozen() -> bool:
    """True when running from a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False))


def app_root() -> Path:
    """Root that contains app/, third_party/, examples/ and docs/ on disk."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def configure_imageio_ffmpeg() -> Path | None:
    """Point imageio-ffmpeg at the bundled ffmpeg binary in a frozen build.

    ``imageio_ffmpeg`` locates its binary via ``pkg_resources``.  In a
    PyInstaller onefile bundle that can be brittle; setting
    ``IMAGEIO_FFMPEG_EXE`` makes ``get_ffmpeg_exe()`` use the extracted data
    file directly.  No-op in a source checkout.
    """
    import os

    if not is_frozen():
        return None
    base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    candidates = sorted(
        (base / "imageio_ffmpeg" / "binaries").glob("ffmpeg*.exe")
    )
    if not candidates:
        candidates = sorted(base.glob("imageio_ffmpeg/binaries/ffmpeg*.exe"))
    if candidates:
        os.environ.setdefault("IMAGEIO_FFMPEG_EXE", str(candidates[0]))
        return candidates[0]
    return None


def default_work_dir() -> Path:
    """Default work directory beside the EXE (frozen) or in the repo (source)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent / "work"
    return app_root() / "work"


def settings_path() -> Path:
    """Location of app_settings.json (next to the EXE when frozen).

    When the running script is a test/smoke under ``<root>/tests`` a throwaway
    file in the temp dir is used instead, so tests never overwrite the user's
    real settings (loading + MainWindow.save() round-trips used to clobber it).
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent / "app_settings.json"
    try:
        argv0 = Path(sys.argv[0]).resolve()
        is_test = argv0.parent.name == "tests" or "pytest" in str(argv0).lower()
        if is_test:
            return Path(tempfile.gettempdir()) / "openems_gui_test_settings.json"
    except Exception:  # noqa: BLE001
        pass
    return app_root() / "app_settings.json"
