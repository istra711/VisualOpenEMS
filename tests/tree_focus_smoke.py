"""Regression smoke: tree click -> Mesh Viewer slice focus.

A real single-row click must move the slice plane to the middle of the selected
object's extent (strip z 1.000…1.035 -> z 1.0175).  A programmatic tree rebuild
or a multi-selection must leave the current plane untouched.

Run with the WinPython interpreter used for the GUI:
    python tests/tree_focus_smoke.py
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QListWidgetItem  # noqa: E402

from app.settings import AppSettings  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402


def _pump(app: QApplication, rounds: int = 5) -> None:
    for _ in range(rounds):
        app.processEvents()
        time.sleep(0.01)


def _item(text: str, index: int) -> QListWidgetItem:
    it = QListWidgetItem(text)
    it.setData(Qt.UserRole, "prim")
    it.setData(Qt.UserRole + 1, index)
    return it


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = MainWindow(AppSettings.load())
    viewer = win.mesh_viewer

    strip = {
        "name": "strip",
        "kind": "box",
        "material": "copper",
        "start": (0.0, 2.0, 1.0),
        "stop": (10.0, 3.0, 1.035),
    }
    ground = {
        "name": "gnd",
        "kind": "box",
        "material": "copper",
        "start": (0.0, 0.0, 0.0),
        "stop": (10.0, 4.0, 0.035),
    }
    win.primitives = [strip, ground]
    win.project.primitives = [strip, ground]
    viewer.set_primitives(win.primitives)
    viewer.cmb_view.setCurrentText("XY slice")
    viewer.spn_plane.setRange(-10.0, 10.0)
    viewer.spn_plane.setValue(0.0)

    win.tree.clear()
    win.tree.addItem(_item("Prim: strip (box/copper)", 0))
    win.tree.addItem(_item("Prim: gnd (box/copper)", 1))
    win._tree_rebuilding = False
    win.tree.setCurrentRow(0)
    _pump(app)

    assert abs(float(viewer.spn_plane.value()) - 1.0175) < 1e-3, (
        "single click did not focus the strip",
        viewer.spn_plane.value(),
    )
    assert viewer.highlight().get("label") == "Prim: strip", viewer.highlight()

    # A programmatic rebuild re-selects the row but must not move the plane.
    viewer.spn_plane.setValue(0.5)
    win._tree_rebuilding = True
    win._on_tree_selection_changed()
    _pump(app)
    assert abs(float(viewer.spn_plane.value()) - 0.5) < 1e-9, (
        "tree rebuild moved the plane",
        viewer.spn_plane.value(),
    )
    win._tree_rebuilding = False

    # Multi-selection must not move the plane either.
    win.tree.item(0).setSelected(True)
    win.tree.item(1).setSelected(True)
    viewer.spn_plane.setValue(0.5)
    win._on_tree_selection_changed()
    _pump(app)
    assert abs(float(viewer.spn_plane.value()) - 0.5) < 1e-9, (
        "multi-selection moved the plane",
        viewer.spn_plane.value(),
    )

    win.close()
    app.processEvents()
    print("TREE FOCUS SMOKE PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
