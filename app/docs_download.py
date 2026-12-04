"""Download and extract the separately released documentation/tutorial ZIPs.

The GUI EXE stays small: guides and tutorial videos live in release assets.
This module is Qt-free so it can be tested without a display.  Downloads are
verified against the release's ``SHA256SUMS.txt`` and extracted with a
path-traversal guard.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import ssl
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable

from app.paths import REPO_URL

#: Release assets are versioned; the running app downloads its own version.
RELEASE_DOWNLOAD_URL = REPO_URL + "/releases/download/v{version}"
CHECKSUMS_NAME = "SHA256SUMS.txt"
USER_AGENT = "VisualopenEMS-docs-downloader"

ASSET_NAMES = {
    "help": "VisualopenEMS_Help_v{version}.zip",
    "tutorials": "VisualopenEMS_Tutorials_v{version}.zip",
}

#: Display names/sizes used by the dialog (actual size is shown after download).
ASSET_LABELS = {
    "help": "Documentation (guides, images, README)",
    "tutorials": "Tutorial videos and slides",
}


class DownloadError(RuntimeError):
    """A download or archive problem that should be shown to the user."""


class DownloadCancelled(DownloadError):
    """The user cancelled the transfer."""


def asset_name(version: str, kind: str) -> str:
    try:
        return ASSET_NAMES[kind].format(version=version)
    except KeyError as exc:
        raise ValueError(f"unknown documentation asset: {kind}") from exc


def asset_url(version: str, kind: str) -> str:
    return f"{RELEASE_DOWNLOAD_URL.format(version=version)}/{asset_name(version, kind)}"


def checksums_url(version: str) -> str:
    return f"{RELEASE_DOWNLOAD_URL.format(version=version)}/{CHECKSUMS_NAME}"


def parse_sha256sums(text: str) -> dict[str, str]:
    """Parse ``sha256sum`` output (``<hex>  <name>``) into a name->hash map."""
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        digest, name = parts[0].lower(), parts[1].strip().lstrip("*")
        if len(digest) == 64 and all(c in "0123456789abcdef" for c in digest):
            out[name] = digest
    return out


def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:  # noqa: BLE001 - fall back to the platform trust store
        return ssl.create_default_context()


def _open_url(url: str, timeout: float):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    kwargs: dict = {"timeout": timeout}
    if url.startswith("https://"):
        kwargs["context"] = _ssl_context()
    return urllib.request.urlopen(request, **kwargs)


def download_text(url: str, timeout: float = 30.0) -> str:
    try:
        with _open_url(url, timeout) as response:
            return response.read().decode("utf-8", "replace")
    except OSError as exc:
        raise DownloadError(
            f"Could not download {url}\n{exc}\n\n"
            "Check the internet connection or use the release page."
        ) from exc


def download_file(
    url: str,
    destination: Path | str,
    expected_sha256: str | None = None,
    *,
    progress: Callable[[int, int], None] | None = None,
    cancel=None,
    timeout: float = 60.0,
) -> Path:
    """Download ``url`` to ``destination``, verify its hash and return it."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_name(destination.name + ".part")
    digest = hashlib.sha256()
    done = 0
    try:
        with _open_url(url, timeout) as response:
            try:
                total = int(response.headers.get("Content-Length") or 0)
            except (TypeError, ValueError):
                total = 0
            with temp.open("wb") as fh:
                while True:
                    if cancel is not None and cancel.is_set():
                        raise DownloadCancelled("Download cancelled.")
                    chunk = response.read(256 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    if progress is not None:
                        progress(done, total)
        actual = digest.hexdigest()
        if expected_sha256 and actual.lower() != expected_sha256.lower():
            raise DownloadError(
                "The downloaded file failed the SHA-256 check "
                f"(expected {expected_sha256}, got {actual})."
            )
        os.replace(temp, destination)
        return destination
    except DownloadCancelled:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    except Exception as exc:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        if isinstance(exc, DownloadError):
            raise
        raise DownloadError(f"Download failed:\n{exc}") from exc


def _is_unsafe_member(name: str, info: zipfile.ZipInfo) -> bool:
    pure = PurePosixPath(name.replace("\\", "/"))
    if pure.is_absolute() or ".." in pure.parts:
        return True
    # Reject symlinks: they could point outside the extraction directory.
    mode = (info.external_attr >> 16) & 0o170000
    return mode == 0o120000


def safe_extract_zip(
    zip_path: Path | str,
    destination: Path | str,
    *,
    cancel=None,
) -> Path:
    """Extract a ZIP below ``destination`` without path traversal."""
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    try:
        zf = zipfile.ZipFile(zip_path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise DownloadError(f"Cannot open the downloaded archive:\n{exc}") from exc
    with zf:
        for info in zf.infolist():
            if cancel is not None and cancel.is_set():
                raise DownloadCancelled("Extraction cancelled.")
            name = info.filename
            if name.endswith("/"):
                continue
            if _is_unsafe_member(name, info):
                raise DownloadError(
                    f"The archive contains an unsafe path: {name!r}"
                )
            target = (destination / Path(*PurePosixPath(name).parts)).resolve()
            try:
                target.relative_to(destination)
            except ValueError as exc:
                raise DownloadError(
                    f"The archive escapes the target folder: {name!r}"
                ) from exc
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    return destination


def docs_status(install_dir: Path | str) -> dict[str, bool]:
    """Return whether the separately downloaded help/tutorials are present."""
    base = Path(install_dir)
    docs = base / "docs"
    tutorial = docs / "tutorial"
    help_ok = (docs / "ANLEITUNG_DE.md").is_file() or (
        docs / "ANLEITUNG_EN.md"
    ).is_file()
    tutorial_ok = tutorial.is_dir() and (
        (tutorial / "README.md").is_file()
        or next(tutorial.glob("*.mp4"), None) is not None
    )
    return {"help": help_ok, "tutorials": tutorial_ok}


def download_and_extract(
    version: str,
    kind: str,
    install_dir: Path | str,
    *,
    progress: Callable[[int, int], None] | None = None,
    cancel=None,
) -> Path:
    """Download one release asset, verify it and extract it next to the EXE."""
    install_dir = Path(install_dir)
    name = asset_name(version, kind)
    sums = parse_sha256sums(download_text(checksums_url(version)))
    expected = sums.get(name)
    if expected is None:
        raise DownloadError(
            f"{CHECKSUMS_NAME} has no entry for {name}.\n"
            "The release may be incomplete; use the release page."
        )
    with tempfile.TemporaryDirectory(prefix="visualopenems-docs-") as tmp:
        zip_path = Path(tmp) / name
        download_file(
            asset_url(version, kind),
            zip_path,
            expected,
            progress=progress,
            cancel=cancel,
        )
        safe_extract_zip(zip_path, install_dir, cancel=cancel)
    return install_dir
