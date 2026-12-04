"""Tests for the in-app docs/tutorial downloader (Qt-free)."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import pytest

from app import docs_download


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_docs_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("docs/ANLEITUNG_DE.md", "# Anleitung\n")
        zf.writestr("docs/tutorial/README.md", "# Tutorial\n")
        zf.writestr("README.md", "# Readme\n")


def test_parse_sha256sums_accepts_sha256sum_format() -> None:
    digest = "A" * 64
    text = (
        "# comment\n"
        f"{digest}  VisualopenEMS.exe\n"
        f"{digest.lower()} *VisualopenEMS_Help_v1.zip\n"
        "not-a-hash  ignored.zip\n"
    )
    parsed = docs_download.parse_sha256sums(text)
    assert parsed["VisualopenEMS.exe"] == digest.lower()
    assert parsed["VisualopenEMS_Help_v1.zip"] == digest.lower()
    assert "ignored.zip" not in parsed


def test_asset_urls_are_versioned() -> None:
    assert docs_download.asset_name("1.2.3", "help") == (
        "VisualopenEMS_Help_v1.2.3.zip"
    )
    assert docs_download.asset_name("1.2.3", "tutorials") == (
        "VisualopenEMS_Tutorials_v1.2.3.zip"
    )
    assert docs_download.asset_url("1.2.3", "help").endswith(
        "/download/v1.2.3/VisualopenEMS_Help_v1.2.3.zip"
    )
    assert docs_download.checksums_url("1.2.3").endswith(
        "/download/v1.2.3/SHA256SUMS.txt"
    )
    with pytest.raises(ValueError):
        docs_download.asset_name("1.2.3", "unknown")


def test_safe_extract_and_status(tmp_path) -> None:
    archive = tmp_path / "help.zip"
    _make_docs_zip(archive)
    target = tmp_path / "install"

    docs_download.safe_extract_zip(archive, target)

    assert (target / "docs" / "ANLEITUNG_DE.md").is_file()
    assert (target / "README.md").is_file()
    status = docs_download.docs_status(target)
    assert status == {"help": True, "tutorials": True}


def test_safe_extract_rejects_path_traversal(tmp_path) -> None:
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("../outside.txt", "no")
    with pytest.raises(docs_download.DownloadError, match="unsafe path"):
        docs_download.safe_extract_zip(archive, tmp_path / "install")
    assert not (tmp_path / "outside.txt").exists()


def test_download_file_verifies_checksum(tmp_path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(b"documentation" * 1000)
    target = tmp_path / "downloaded.bin"

    docs_download.download_file(
        source.as_uri(), target, _sha(source)
    )
    assert target.read_bytes() == source.read_bytes()

    with pytest.raises(docs_download.DownloadError, match="SHA-256"):
        docs_download.download_file(
            source.as_uri(), tmp_path / "bad.bin", "0" * 64
        )
    assert not (tmp_path / "bad.bin").exists()


def test_download_and_extract_uses_release_checksums(tmp_path, monkeypatch) -> None:
    archive = tmp_path / "VisualopenEMS_Help_v9.9.9.zip"
    _make_docs_zip(archive)
    sums = tmp_path / "SHA256SUMS.txt"
    sums.write_text(
        f"{_sha(archive)}  {archive.name}\n", encoding="utf-8"
    )
    target = tmp_path / "install"

    monkeypatch.setattr(
        docs_download, "checksums_url", lambda version: sums.as_uri()
    )
    monkeypatch.setattr(
        docs_download, "asset_url", lambda version, kind: archive.as_uri()
    )
    docs_download.download_and_extract("9.9.9", "help", target)

    assert (target / "docs" / "ANLEITUNG_DE.md").is_file()
    assert docs_download.docs_status(target)["help"] is True


def test_download_and_extract_rejects_missing_checksum(tmp_path, monkeypatch) -> None:
    sums = tmp_path / "SHA256SUMS.txt"
    sums.write_text("0" * 64 + "  other.zip\n", encoding="utf-8")
    monkeypatch.setattr(
        docs_download, "checksums_url", lambda version: sums.as_uri()
    )
    with pytest.raises(docs_download.DownloadError, match="no entry"):
        docs_download.download_and_extract("9.9.9", "help", tmp_path / "install")
