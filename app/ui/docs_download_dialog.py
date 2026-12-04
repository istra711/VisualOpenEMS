"""In-app downloader for the separate documentation/tutorial archives."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QThread, QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app import __version__
from app.docs_download import (
    DownloadCancelled,
    download_and_extract,
    docs_status,
)
from app.paths import RELEASES_URL, install_dir, is_frozen


class _DocsDownloadWorker(QThread):
    """Download/extract one archive without blocking the UI."""

    progress = Signal(int, int)  # bytes done, bytes total (0 = unknown)
    extracted = Signal(str)
    failed = Signal(str)

    def __init__(self, version: str, kind: str, target: Path) -> None:
        super().__init__()
        self._version = version
        self._kind = kind
        self._target = target
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        try:
            path = download_and_extract(
                self._version,
                self._kind,
                self._target,
                progress=lambda done, total: self.progress.emit(done, total),
                cancel=self._cancel,
            )
            self.extracted.emit(str(path))
        except DownloadCancelled:
            self.failed.emit("Cancelled.")
        except Exception as exc:  # noqa: BLE001 - shown in the dialog
            self.failed.emit(str(exc))


class DocsDownloadDialog(QDialog):
    """Download help/tutorials into the folder that contains the EXE."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        target_dir: Path | None = None,
        version: str | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Documentation & tutorials")
        self.resize(640, 380)
        self._version = version or __version__
        self._target_dir = Path(target_dir) if target_dir else install_dir()
        self._worker: _DocsDownloadWorker | None = None

        root = QVBoxLayout(self)
        intro = QLabel(
            "Documentation and tutorial videos are separate downloads so the "
            "EXE stays small. Download them once; they are extracted next to "
            "VisualopenEMS.exe and the Help menu then opens the local files."
        )
        intro.setWordWrap(True)
        root.addWidget(intro)

        target = QLabel(
            f"Target folder: <code>{self._target_dir}</code>"
        )
        target.setTextFormat(Qt.TextFormat.RichText)
        target.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        target.setWordWrap(True)
        root.addWidget(target)

        self._note = QLabel("")
        self._note.setWordWrap(True)
        self._note.setStyleSheet("color: #8a5a00;")
        root.addWidget(self._note)

        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        grid.addWidget(QLabel("<b>Package</b>"), 0, 0)
        grid.addWidget(QLabel("<b>Status</b>"), 0, 1)

        self.lbl_help = QLabel("")
        self.btn_help = QPushButton("Download…")
        self.btn_help.clicked.connect(lambda: self._start("help"))
        grid.addWidget(QLabel("Documentation (guides, images, README)"), 1, 0)
        grid.addWidget(self.lbl_help, 1, 1)
        grid.addWidget(self.btn_help, 1, 2)

        self.lbl_tutorials = QLabel("")
        self.btn_tutorials = QPushButton("Download…")
        self.btn_tutorials.clicked.connect(lambda: self._start("tutorials"))
        grid.addWidget(QLabel("Tutorial videos and slides"), 2, 0)
        grid.addWidget(self.lbl_tutorials, 2, 1)
        grid.addWidget(self.btn_tutorials, 2, 2)
        root.addLayout(grid)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        root.addWidget(self.progress)
        self.lbl_progress = QLabel("")
        self.lbl_progress.setWordWrap(True)
        root.addWidget(self.lbl_progress)
        root.addStretch(1)

        buttons = QHBoxLayout()
        self.btn_folder = QPushButton("Open docs folder")
        self.btn_folder.clicked.connect(self._open_folder)
        self.btn_release = QPushButton("Release page")
        self.btn_release.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(RELEASES_URL))
        )
        buttons.addWidget(self.btn_folder)
        buttons.addWidget(self.btn_release)
        buttons.addStretch(1)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        box.rejected.connect(self.reject)
        buttons.addWidget(box)
        root.addLayout(buttons)

        if not is_frozen():
            self._note.setText(
                "Source checkout: the docs are already in the repository. "
                "The downloader is intended for the packaged EXE."
            )
            self.btn_help.setEnabled(False)
            self.btn_tutorials.setEnabled(False)
        self._refresh()

    # ------------------------------------------------------------------ state
    def _refresh(self) -> None:
        status = docs_status(self._target_dir)
        for installed, label, button in (
            (status["help"], self.lbl_help, self.btn_help),
            (status["tutorials"], self.lbl_tutorials, self.btn_tutorials),
        ):
            label.setText("installed" if installed else "not installed")
            label.setStyleSheet(
                "color: #2e7d32;" if installed else "color: #8a5a00;"
            )
            button.setText("Re-download…" if installed else "Download…")

    def _set_busy(self, busy: bool) -> None:
        for button in (self.btn_help, self.btn_tutorials):
            button.setEnabled(not busy and is_frozen())
        self.btn_folder.setEnabled(not busy)
        self.btn_release.setEnabled(not busy)

    # --------------------------------------------------------------- download
    def _start(self, kind: str) -> None:
        if self._worker is not None:
            return
        self._set_busy(True)
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)
        self.lbl_progress.setText("Contacting GitHub…")
        worker = _DocsDownloadWorker(self._version, kind, self._target_dir)
        self._worker = worker
        worker.progress.connect(self._on_progress)
        worker.extracted.connect(self._on_extracted)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(self._on_worker_finished)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _on_progress(self, done: int, total: int) -> None:
        if total > 0:
            self.progress.setRange(0, total)
            self.progress.setValue(done)
            self.lbl_progress.setText(
                f"Downloading {done / 1e6:.1f} / {total / 1e6:.1f} MB…"
            )
        else:
            self.progress.setRange(0, 0)
            self.lbl_progress.setText(f"Downloading {done / 1e6:.1f} MB…")

    def _on_extracted(self, path: str) -> None:
        self._refresh()
        self.lbl_progress.setText("Downloaded and extracted.")
        QMessageBox.information(
            self,
            "Documentation & tutorials",
            "Downloaded and extracted to:\n"
            f"{path}\n\nThe Help menu now opens the local files.",
        )

    def _on_failed(self, message: str) -> None:
        if message.startswith("Cancelled"):
            self.lbl_progress.setText("Download cancelled.")
            return
        self.lbl_progress.setText("Download failed — see the message.")
        QMessageBox.warning(
            self,
            "Documentation & tutorials",
            message
            + "\n\nYou can also download the archives manually from:\n"
            + RELEASES_URL,
        )

    def _on_worker_finished(self) -> None:
        self._worker = None
        self._set_busy(False)
        self.progress.setVisible(False)

    # ------------------------------------------------------------------ misc
    def _open_folder(self) -> None:
        folder = self._target_dir / "docs"
        if not folder.is_dir():
            folder = self._target_dir
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._worker is not None and self._worker.isRunning():
            answer = QMessageBox.question(
                self,
                "Download running",
                "Cancel the running download and close?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self._worker.cancel()
            if not self._worker.wait(5000):
                QMessageBox.warning(
                    self,
                    "Download running",
                    "The download is still stopping. Please try again in a "
                    "moment.",
                )
                event.ignore()
                return
        self._worker = None
        event.accept()
