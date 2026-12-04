"""Shared warning when MP4 export needs a system FFmpeg that is missing."""

from __future__ import annotations

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox, QWidget

from app.paths import (
    FFMPEG_DOWNLOAD_URL,
    FFMPEG_WINDOWS_BUILD_URL,
    ffmpeg_install_hint,
)


def show_missing_ffmpeg(parent: QWidget | None = None, title: str = "FFmpeg required") -> None:
    """Show the install hint with a clickable download link.

    The app never downloads FFmpeg itself; it only explains what is missing and
    where to get it.  GIF export needs no FFmpeg and keeps working.
    """
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(title)
    box.setTextFormat(Qt.TextFormat.RichText)
    box.setText(
        "<b>MP4 export requires FFmpeg.</b><br><br>"
        "FFmpeg was not found on this system. Install it and make sure "
        "<tt>ffmpeg.exe</tt> is on <tt>PATH</tt> (or set "
        "<tt>IMAGEIO_FFMPEG_EXE</tt> to its full path).<br><br>"
        f'Download: <a href="{FFMPEG_DOWNLOAD_URL}">{FFMPEG_DOWNLOAD_URL}</a><br>'
        f'Windows builds: <a href="{FFMPEG_WINDOWS_BUILD_URL}">'
        f"{FFMPEG_WINDOWS_BUILD_URL}</a><br><br>"
        "Quick install (Windows): <tt>winget install Gyan.FFmpeg</tt><br><br>"
        "Animated GIF export needs no FFmpeg."
    )
    box.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
    box.setDetailedText(ffmpeg_install_hint())
    download = box.addButton(
        "Open download page", QMessageBox.ButtonRole.ActionRole
    )
    box.addButton(QMessageBox.StandardButton.Ok)
    box.exec()
    if box.clickedButton() is download:
        QDesktopServices.openUrl(QUrl(FFMPEG_WINDOWS_BUILD_URL))
