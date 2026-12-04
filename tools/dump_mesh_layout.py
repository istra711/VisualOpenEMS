"""Print the live Mesh Viewer layout sizes.

Run with the WinPython 3.11 interpreter (the same one used for the GUI):
    C:\\Python\\WPy64-31150\\python-3.11.5.amd64\\python.exe tools\\dump_mesh_layout.py

Optional: pass a project path as the first argument.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import __version__  # noqa: E402
from app.settings import AppSettings  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402


def pump(app: QApplication, seconds: float = 2.0) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.05)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow(AppSettings.load())
    window.showMaximized()
    pump(app, 1.0)

    if len(sys.argv) > 1:
        project = Path(sys.argv[1])
        if project.is_file():
            window._open_project_path(project)
            pump(app, 5.0)
    window.tabs.setCurrentIndex(window.mesh_viewer_tab_index)
    pump(app, 5.0)

    viewer = window.mesh_viewer
    page = window.tabs.widget(window.mesh_viewer_tab_index)
    print(f"version: {__version__}")
    print(f"window: {window.width()}x{window.height()}")
    print(f"tabs: {window.tabs.width()}x{window.tabs.height()}")
    print(f"page: {page.width()}x{page.height()} (is viewer: {page is viewer})")
    print(f"viewer: {viewer.width()}x{viewer.height()}")
    print(f"right_split: {window.right_split.sizes()}")
    print(
        f"log: visible={window.log_panel.isVisible()} "
        f"hidden={window.log_panel.isHidden()} "
        f"min_h={window.log_panel.minimumHeight()} "
        f"max_h={window.log_panel.maximumHeight()} "
        f"size={window.log_panel.width()}x{window.log_panel.height()}"
    )
    print(
        f"mesh_split: {viewer._split.sizes()} "
        f"editor_visible={viewer._editor_panel.isVisible()} "
        f"editor_hidden={viewer._editor_panel.isHidden()} "
        f"editor_min_w={viewer._editor_panel.minimumWidth()} "
        f"editor_max_w={viewer._editor_panel.maximumWidth()} "
        f"editor_size={viewer._editor_panel.width()}x{viewer._editor_panel.height()}"
    )
    print(f"plot_tabs: {viewer.plot_tabs.width()}x{viewer.plot_tabs.height()}")
    print(f"slice_host: {viewer.slice_host.width()}x{viewer.slice_host.height()}")
    canvas = viewer.canvas_slice
    figure = viewer.fig_slice
    dpr = canvas.devicePixelRatioF()
    print(
        f"canvas: {canvas.width()}x{canvas.height()} "
        f"dpr={dpr:.3f} figure_dpi={figure.dpi:.1f}"
    )
    print(
        f"figure inches: {figure.get_size_inches().tolist()} "
        f"figure_px={figure.bbox.max.tolist()} "
        f"canvas_px={[canvas.width() * dpr, canvas.height() * dpr]}"
    )
    for ax in figure.axes:
        print(
            f"axes: bbox={ax.bbox.bounds} "
            f"xlim={ax.get_xlim()} ylim={ax.get_ylim()} "
            f"aspect={ax.get_aspect()}"
        )
    print(
        f"fill button: text={viewer.btn_aspect.text()!r} "
        f"checked={viewer.btn_aspect.isChecked()} "
        f"equal_aspect={viewer._equal_aspect}"
    )
    print(
        f"maximized={getattr(window, '_mesh_viewer_maximized', None)} "
        f"auto_max_done={getattr(window, '_mesh_viewer_auto_max_done', None)}"
    )
    shot = ROOT / "work" / "mesh_layout_dump.png"
    shot.parent.mkdir(parents=True, exist_ok=True)
    window.grab().save(str(shot))
    print(f"screenshot: {shot}")
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
