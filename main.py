"""VisualopenEMS — entry point for direct runs and the PyInstaller bundle.

Delegates to :func:`app.main.main` (same code path as ``python app\\main.py``);
adds a crash log for the windowed frozen EXE, which has no console.
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path


def _bundle_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent


ROOT = _bundle_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if "--check-ffmpeg" in sys.argv:
    # Hidden post-build check: FFmpeg is a system installation now, so report
    # whether it is resolvable through imageio-ffmpeg.  The windowed EXE has no
    # console, so write the result to a file.  Exit code 2 means "not installed"
    # (the app then shows the download warning on MP4 export).
    from app.paths import configure_imageio_ffmpeg, ffmpeg_install_hint

    args = sys.argv[sys.argv.index("--check-ffmpeg") + 1 :]
    out = (
        Path(args[0])
        if args and not args[0].startswith("-")
        else Path(sys.executable).with_suffix(".ffmpeg.txt")
    )
    ffmpeg = configure_imageio_ffmpeg()
    if ffmpeg is None:
        out.write_text("MISSING\n" + ffmpeg_install_hint(), encoding="utf-8")
        raise SystemExit(2)
    try:
        import imageio_ffmpeg

        resolved = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # noqa: BLE001 - diagnostic only
        out.write_text(
            f"FAILED to use {ffmpeg}\n{e!r}\n", encoding="utf-8"
        )
        raise SystemExit(3)
    out.write_text(f"{ffmpeg}\nresolved: {resolved}\n", encoding="utf-8")
    raise SystemExit(0)

if "--check-sparams" in sys.argv:
    # Hidden post-build smoke test: importing skrf is lazy (first S-Params
    # load), so a broken bundle only showed up at the end of a long run.
    # Load a bundled Touchstone or the path given on the command line.
    import traceback

    from app.postproc.sparams import load_network_with_source

    args = [a for a in sys.argv[sys.argv.index("--check-sparams") + 1 :] if not a.startswith("-")]
    if len(args) >= 2:
        source, out = Path(args[0]), Path(args[1])
    elif len(args) == 1:
        # One argument means "where to write the result" (built-in sample).
        source, out = None, Path(args[0])
    else:
        source = None
        out = Path(sys.executable).with_suffix(".sparams.txt")
    try:
        if source is None:
            import tempfile

            source = Path(tempfile.gettempdir()) / "visualopenems_check.s1p"
            source.write_text(
                "# Hz S RI R 50\n1e9 0.0 0.0\n2e9 0.0 0.0\n", encoding="utf-8"
            )
        network, used = load_network_with_source(source)
        out.write_text(
            f"OK {used}\n{network}\n", encoding="utf-8"
        )
        raise SystemExit(0)
    except Exception:
        out.write_text(traceback.format_exc(), encoding="utf-8")
        raise SystemExit(1)

if "--check-docs-download" in sys.argv:
    # Hidden post-build check for the in-app downloader (certifi/SSL, checksum,
    # extraction).  Usage: --check-docs-download <version> <kind> <target> [out]
    import traceback

    from app.docs_download import docs_status, download_and_extract

    args = [
        a
        for a in sys.argv[sys.argv.index("--check-docs-download") + 1 :]
        if not a.startswith("-")
    ]
    if len(args) < 3:
        raise SystemExit("usage: --check-docs-download VERSION KIND TARGET [OUT]")
    version, kind, target = args[0], args[1], Path(args[2])
    out = Path(args[3]) if len(args) >= 4 else Path(sys.executable).with_suffix(
        ".docs.txt"
    )
    try:
        download_and_extract(version, kind, target)
        out.write_text(
            f"OK {target}\nstatus={docs_status(target)}\n", encoding="utf-8"
        )
        raise SystemExit(0)
    except Exception:
        out.write_text(traceback.format_exc(), encoding="utf-8")
        raise SystemExit(1)

from app.main import main  # noqa: E402


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        # windowed bundles swallow tracebacks — persist them for debugging
        try:
            base = (
                Path(sys.executable).resolve().parent
                if getattr(sys, "frozen", False)
                else ROOT
            )
            (base / "main_crash.log").write_text(
                traceback.format_exc(), encoding="utf-8"
            )
        except OSError:
            pass
        raise
