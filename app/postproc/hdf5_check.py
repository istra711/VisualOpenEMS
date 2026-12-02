"""Friendly diagnostics for openEMS HDF5 files.

openEMS keeps writing (or pre-allocating) HDF5 dumps while the solver runs.
If the disk fills, the solver does **not** abort: the files end up with a
superblock EOF larger than the real file size.  HDF5 then refuses to open them
with a low-level ``truncated file: eof = ..., stored_eof = ...`` message.

The GUI should explain that condition instead of showing the HDF5 stack trace:
free space, reduce/disable the large dump, and rerun.
"""

from __future__ import annotations

from pathlib import Path


def describe_hdf5_error(path: Path | str, exc: BaseException) -> str:
    """One-line explanation for a failed HDF5 open, with recovery advice."""
    name = Path(path).name
    message = str(exc).strip()
    lower = message.lower()
    if "truncated" in lower or "stored_eof" in lower:
        return (
            f"{name} is truncated ({message}). The run most likely filled the "
            "disk while writing this dump. Free space, reduce or disable the "
            "large field dump (3D time-domain Et / a plane or coarser "
            "sub-sampling), and rerun. The existing file cannot be used for "
            "NF2FF or VTK conversion."
        )
    return f"{name}: {message or exc.__class__.__name__}"


def check_hdf5_file(path: Path | str) -> str | None:
    """Return a friendly error for an unreadable/truncated HDF5 file, else None."""
    import h5py

    try:
        with h5py.File(path, "r") as handle:
            # Touch the root group so the superblock and object headers are read.
            _ = list(handle.keys())
        return None
    except Exception as exc:  # noqa: BLE001
        return describe_hdf5_error(path, exc)


def first_broken_hdf5(paths) -> tuple[Path, str] | None:
    """First broken file of ``paths`` plus its explanation, or None."""
    for path in paths:
        problem = check_hdf5_file(path)
        if problem:
            return Path(path), problem
    return None
