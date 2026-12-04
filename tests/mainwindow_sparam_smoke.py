import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from PySide6.QtWidgets import QApplication

from app.settings import AppSettings
from app.ui.main_window import MainWindow
from app.ui.sparam_viewer import SParamViewer


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    # This smoke must not depend on the layout of the last GUI session: a
    # saved "Mesh Viewer" tab would consume the one-shot auto-maximize during
    # MainWindow construction, before the test can visit the tab.
    settings = AppSettings.load()
    settings.current_tab = ""
    settings.log_panel_visible = True
    w = MainWindow(settings)
    w.tabs.setCurrentIndex(0)
    w.btn_log_toggle.setChecked(True)
    w._apply_log_panel_visibility(True)
    tabs = [w.sparam_tabs.tabText(i) for i in range(w.sparam_tabs.count())]
    print("tabs:", tabs)
    assert "S-Params" in tabs
    assert isinstance(w.sparam_viewer, SParamViewer)
    # Load a small result without show() (the old work/patch_prod fixture is
    # not guaranteed to exist in a fresh checkout).
    import shutil
    import tempfile

    touch_dir = Path(tempfile.mkdtemp(prefix="sparam_smoke_"))
    touch = touch_dir / "sparams.s1p"
    touch.write_text(
        "# Hz S RI R 50\n1e9 0.5 0.1\n2e9 0.4 0.2\n", encoding="utf-8"
    )
    try:
        assert w.sparam_viewer.load_path(touch), w.sparam_viewer.last_load_error
        print("viewer info:", w.sparam_viewer.lbl_info.text())
        w.sparam_viewer._goto_min()
        print(
            "markers:",
            w.sparam_viewer.markers,
            "rows",
            w.sparam_viewer.marker_list.count(),
        )
    finally:
        shutil.rmtree(touch_dir, ignore_errors=True)

    # "Scan work dir" searches the GLOBAL work dir, not just the project scope
    import shutil
    import tempfile

    tmp = Path(tempfile.mkdtemp(prefix="sparam_scan_"))
    try:
        empty_proj = tmp / "empty_proj"
        empty_proj.mkdir()
        decoy_dir = tmp / "other_proj" / "sparams"
        decoy_dir.mkdir(parents=True)
        (decoy_dir / "sparams.s1p").write_text(
            "# MHz S RI R 50\n100 0.5 0.1\n200 0.4 0.2\n", encoding="utf-8"
        )
        w.sparam_viewer.scan_root = tmp
        w.sparam_viewer.set_work_dir(empty_proj)  # scoped: nothing here
        assert w.sparam_viewer.file_list.count() == 0
        w.sparam_viewer.btn_scan.click()  # the "Scan work dir" button
        assert w.sparam_viewer.file_list.count() == 1, (
            "Scan work dir did not find the other project's S-params"
        )
        print("[scan] Scan work dir finds results outside the project scope OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Fit NF2FF must push the new box to the Mesh Viewer (no rebuild needed)
    w._on_load_patch()
    calls: list = []
    w.mesh_viewer.set_nf2ff = lambda box=None: calls.append(box)
    w._on_fit_nf2ff()  # no built mesh yet -> hint only, viewer untouched
    assert not calls, "fit without a built mesh must not call set_nf2ff"
    w.mesh_viewer._csx = object()  # pretend the mesh is built
    w._on_fit_nf2ff()
    assert calls and calls[-1] is w.project.nf2ff, "Fit NF2FF did not update the viewer"
    print("fit nf2ff -> viewer:", calls[-1].start, "->", calls[-1].stop)
    w.mesh_viewer._csx = None

    # NF2FF band-grid combo round-trip through the hidden Sim Params panel.
    idx = w.sim_params.cmb_nf2ff_fast.findData("very_fast")
    assert idx >= 0, "very-fast NF2FF grid option missing"
    w.sim_params.cmb_nf2ff_fast.setCurrentIndex(idx)
    w.sim_params.write_to_project(w.project)
    assert w.project.nf2ff.fast_grid == "very_fast"
    assert w.project.nf2ff.fast_mode is True
    print("NF2FF band grid:", w.project.nf2ff.fast_grid)
    w.sim_params.cmb_nf2ff_fast.setCurrentIndex(
        w.sim_params.cmb_nf2ff_fast.findData("fast")
    )
    w.sim_params.write_to_project(w.project)

    # First Mesh Viewer visit auto-maximizes (log hidden); Restore returns to
    # the normal layout and disables the automatic maximise for later visits.
    w.resize(1200, 800)
    w.show()
    app.processEvents()
    w.tabs.setCurrentIndex(w.mesh_viewer_tab_index)
    app.processEvents()
    assert w._mesh_viewer_auto_max_done, "first visit was not recorded"
    assert w._mesh_viewer_maximized, "first visit did not auto-maximize"
    assert not w.log_panel.isVisible(), "log panel visible after auto-maximize"
    assert w.log_panel.maximumHeight() == 0, "hidden log still reserves height"
    h_auto = w.mesh_viewer.height()
    w.mesh_viewer.btn_maximize.click()  # Restore
    app.processEvents()
    assert not w._mesh_viewer_maximized and w.log_panel.isVisible()
    assert w.log_panel.maximumHeight() > 1000, "shown log keeps a zero max height"
    h_normal = w.mesh_viewer.height()
    assert h_auto > h_normal, f"auto-max did not grow: {h_normal} -> {h_auto}"
    w.mesh_viewer.btn_maximize.click()  # manual Maximize
    app.processEvents()
    assert w._mesh_viewer_maximized and not w.log_panel.isVisible()
    h_manual = w.mesh_viewer.height()
    assert h_manual > h_normal, f"manual maximize did not grow: {h_normal} -> {h_manual}"
    w.mesh_viewer.btn_maximize.click()  # Restore again
    app.processEvents()
    assert not w._mesh_viewer_maximized and w.log_panel.isVisible()
    # Later visits keep the normal layout (the automatic pass is one-shot).
    w.tabs.setCurrentIndex(0)
    app.processEvents()
    w.tabs.setCurrentIndex(w.mesh_viewer_tab_index)
    app.processEvents()
    assert not w._mesh_viewer_maximized and w.log_panel.isVisible()
    print(
        f"mesh viewer: auto-max {h_auto} px, normal {h_normal} px, "
        f"manual {h_manual} px; later visits normal"
    )

    # Settings → Check simulation environment: real WPy64/0.36 probe.
    from unittest.mock import patch

    messages: list[str] = []
    with patch(
        "app.ui.main_window.QMessageBox.information",
        side_effect=lambda *a, **k: messages.append(str(a[2])),
    ):
        w._check_simulation_environment(
            w.settings.simulation_python, w.settings.openems_root
        )
    assert messages and "openEMS" in messages[-1], messages
    print("settings environment check:", messages[-1].splitlines()[:3])
    print("MAINWINDOW SPARAM OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
