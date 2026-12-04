"""Offscreen smoke for the in-app docs/tutorial downloader dialog."""

from __future__ import annotations

import os
import sys
import tempfile
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from PySide6.QtWidgets import QApplication

from app.ui.docs_download_dialog import DocsDownloadDialog


def _make_docs_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("docs/ANLEITUNG_DE.md", "# Anleitung\n")
        zf.writestr("docs/tutorial/README.md", "# Tutorial\n")


def main() -> int:
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory(prefix="docs_dialog_") as tmp:
        target = Path(tmp) / "install"
        target.mkdir()
        dialog = DocsDownloadDialog(target_dir=target, version="9.9.9")
        dialog.show()
        app.processEvents()

        assert dialog.windowTitle() == "Documentation & tutorials"
        assert dialog.lbl_help.text() == "not installed"
        assert dialog.lbl_tutorials.text() == "not installed"
        # Source checkout: downloads are disabled, local docs take precedence.
        assert not dialog.btn_help.isEnabled()
        assert not dialog.btn_tutorials.isEnabled()

        archive = Path(tmp) / "help.zip"
        _make_docs_zip(archive)
        from app.docs_download import safe_extract_zip

        safe_extract_zip(archive, target)
        dialog._refresh()
        assert dialog.lbl_help.text() == "installed"
        assert dialog.lbl_tutorials.text() == "installed"
        assert dialog.btn_help.text().startswith("Re-download")

        # Packaged EXE: the download buttons are enabled (no network in smoke).
        import app.ui.docs_download_dialog as dialog_module

        original = dialog_module.is_frozen
        dialog_module.is_frozen = lambda: True
        try:
            frozen = DocsDownloadDialog(target_dir=target, version="9.9.9")
            assert frozen.btn_help.isEnabled()
            assert frozen.btn_tutorials.isEnabled()
            frozen.close()
        finally:
            dialog_module.is_frozen = original
        print("DOCS DOWNLOAD DIALOG SMOKE PASS")
        dialog.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
