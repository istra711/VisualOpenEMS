"""UI smoke: resonance/Q table and marker placement in the S-parameter viewer."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QDialog,
    QPushButton,
    QTableWidget,
)

from app.ui.sparam_viewer import SParamViewer  # noqa: E402


def _write_s2p(path: Path) -> None:
    f = np.linspace(2.3e9, 2.6e9, 4001)
    f0, q = 2.45e9, 100.0
    s21 = 1.0 / (1.0 + 1j * 2.0 * q * (f - f0) / f0)
    s11 = 1.0 - 0.9 * (1.0 / (1.0 + 1j * 2.0 * q * (f - f0) / f0))
    with path.open("w", encoding="utf-8") as fh:
        fh.write("# HZ S RI R 50\n")
        for fr, a, b in zip(f, s11, s21):
            fh.write(
                f"{fr:.6f} {a.real:.9g} {a.imag:.9g} "
                f"{b.real:.9g} {b.imag:.9g} 0 0 "
                f"{a.real:.9g} {-a.imag:.9g}\n"
            )


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = Path(tempfile.mkdtemp(prefix="sparam_q_"))
    path = tmp / "high_q.s2p"
    try:
        _write_s2p(path)
        viewer = SParamViewer()
        assert viewer.load_path(path), viewer.last_load_error
        viewer.cmb_port.setCurrentText("S21")
        key, results, reflection = viewer._resonance_results()
        assert key == "S21" and reflection is False
        assert len(results) == 1
        assert abs(results[0].f0_hz - 2.45e9) < 1e5
        assert results[0].loaded_q is not None
        assert abs(results[0].loaded_q - 100.0) < 1.0
        assert viewer.btn_q.isEnabled()

        viewer.cmb_port.setCurrentText("S11")
        key, results, reflection = viewer._resonance_results()
        assert key == "S11" and reflection is True
        assert abs(results[0].loaded_q - 100.0) < 2.0

        # The -3 dB markers must use the same accepted-power response as the
        # Q table, otherwise the two show different bandwidths for S11.
        viewer.markers.clear()
        viewer._mark_bandwidth()
        assert len(viewer.markers) == 2
        bw_marker = viewer.markers[1] - viewer.markers[0]
        assert results[0].bandwidth_hz is not None
        assert (
            abs(bw_marker - results[0].bandwidth_hz) / results[0].bandwidth_hz
            < 0.01
        ), (bw_marker, results[0].bandwidth_hz)
        viewer.markers.clear()

        # Open the modal table, verify its row, then click "Mark f0 on plot".
        def interact() -> None:
            dialogs = [
                d
                for d in QApplication.topLevelWidgets()
                if isinstance(d, QDialog) and d.isVisible()
            ]
            dlg = next(
                d for d in dialogs if d.windowTitle().startswith("Resonances / Q")
            )
            table = dlg.findChild(QTableWidget)
            assert table is not None and table.rowCount() == 1
            assert "2.45" in table.item(0, 0).text()
            button = next(
                b
                for b in dlg.findChildren(QPushButton)
                if b.text() == "Mark f0 on plot"
            )
            button.click()

        viewer.cmb_port.setCurrentText("S21")
        QTimer.singleShot(150, interact)
        viewer._show_resonance_dialog()
        assert viewer.markers and abs(viewer.markers[0] - 2.45e9) < 1e5
        viewer.close()
        app.processEvents()
        print("SPARAM Q SMOKE PASS")
        return 0
    finally:
        import shutil

        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
