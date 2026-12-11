"""Offscreen smoke test for applying an MCP live patch to a real MainWindow.

Run it directly with the desktop Python:

    python tests\\gui_live_patch_smoke.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.models.project import Project  # noqa: E402
from app.settings import AppSettings  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402


def main() -> int:
    app = QApplication.instance() or QApplication([])
    root = Path(tempfile.mkdtemp(prefix="voems_live_patch_smoke_"))
    project_path = root / "live.fcsim.json"
    Project.new_default("live").save(project_path)
    window = MainWindow(AppSettings(work_dir=str(root)))
    try:
        window._open_project_path(project_path)
        data = Project.load(project_path).to_dict()
        data["name"] = "live-patched"
        window._replace_project_from_bridge(data, [])
        assert window.project.name == "live-patched", window.project.name
        assert window._has_unsaved_project_changes()
        assert window._current_file_path == project_path
        print("MainWindow live patch smoke OK")
    finally:
        window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
