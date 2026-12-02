"""Tests for the pre-run field-dump disk estimate and truncated-HDF5 advice."""

from __future__ import annotations

import os

import numpy as np
import pytest

from app.models.project import DumpDef, Project
from app.postproc.hdf5_check import check_hdf5_file, describe_hdf5_error
from app.simulation.dump_size import (
    estimate_dump,
    estimate_run_disk_usage,
    format_bytes,
)


def _lines(count: int = 101, step: float = 0.1) -> dict[str, np.ndarray]:
    values = np.arange(count, dtype=float) * step
    return {"x": values, "y": values, "z": values}


def _project_with_dump(dump: DumpDef) -> Project:
    project = Project.new_default("disk")
    project.mesh.drawing_unit = "mm"
    project.mesh.start_frequency = 10.56e9
    project.mesh.stop_frequency = 14.36e9
    project.mesh.target_frequency = 12.46e9
    project.sim.max_timesteps = 50000
    project.sim.field_dumps_enabled = True
    project.sim.nf2ff_enabled = False
    project.nf2ff.enabled = False
    project.dumps = [dump]
    return project


def test_large_3d_time_dump_is_flagged() -> None:
    dump = DumpDef(
        name="Et",
        start=[0.0, 0.0, 0.0],
        stop=[10.0, 10.0, 10.0],
        frequency_domain=False,
        sub_sampling=[1, 1, 1],
    )
    project = _project_with_dump(dump)
    estimate = estimate_run_disk_usage(
        project, _lines(), free_bytes=1_000_000_000
    )
    assert len(estimate.dumps) == 1
    item = estimate.dumps[0]
    assert item.kind == "TD"
    assert item.bytes > 10_000_000_000
    assert estimate.total_bytes > estimate.free_bytes
    assert estimate.fits is False
    text = "\n".join(estimate.summary_lines())
    assert "Et" in text
    assert "truncated" not in text  # the GUI adds that wording in the dialog


def test_plane_frequency_dump_stays_small() -> None:
    dump = DumpDef(
        name="E_plane",
        start=[0.0, 0.0, 0.0],
        stop=[10.0, 0.0, 10.0],
        frequency_domain=True,
        frequencies=[2.4e9, 2.45e9, 2.5e9],
        sub_sampling=[2, 2, 2],
    )
    project = _project_with_dump(dump)
    estimate = estimate_run_disk_usage(
        project, _lines(), free_bytes=1_000_000_000
    )
    item = estimate.dumps[0]
    assert item.kind == "FD"
    assert item.frames == 3
    assert item.bytes < 10_000_000
    assert estimate.fits is True


def test_estimate_single_dump_matches_run_estimate() -> None:
    dump = DumpDef(
        name="E_plane",
        start=[0.0, 0.0, 0.0],
        stop=[10.0, 10.0, 0.0],
        frequency_domain=True,
        frequencies=[2.4e9, 2.45e9],
    )
    project = _project_with_dump(dump)
    lines = _lines()
    item = estimate_dump(project, lines, dump)
    assert item is not None
    estimate = estimate_run_disk_usage(
        project, lines, free_bytes=1_000_000_000
    )
    assert item == estimate.dumps[0]

    dump.enabled = False
    assert estimate_dump(project, lines, dump) is None


def test_nf2ff_faces_are_included() -> None:
    project = Project.new_default("nf")
    project.mesh.drawing_unit = "mm"
    project.mesh.start_frequency = 10.56e9
    project.mesh.stop_frequency = 14.36e9
    project.sim.max_timesteps = 50000
    project.sim.field_dumps_enabled = False
    project.sim.nf2ff_enabled = True
    project.nf2ff.enabled = True
    project.nf2ff.start = [0.0, 0.0, 0.0]
    project.nf2ff.stop = [10.0, 10.0, 10.0]
    estimate = estimate_run_disk_usage(
        project, _lines(), free_bytes=1_000_000_000
    )
    assert [item.kind for item in estimate.dumps] == ["NF2FF"]
    assert estimate.dumps[0].bytes > 0
    assert estimate.dumps[0].frames > 1


def test_format_bytes() -> None:
    assert format_bytes(512) == "512 B"
    assert format_bytes(1536).endswith("KB")
    assert "GB" in format_bytes(5e9)
    assert "TB" in format_bytes(5e12)


def test_truncated_hdf5_is_explained(tmp_path) -> None:
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "dump.h5"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("Mesh/x", data=np.arange(1000, dtype=float))
    size = path.stat().st_size
    os.truncate(path, max(1, size - 32))
    problem = check_hdf5_file(path)
    assert problem is not None
    assert "truncated" in problem.lower()
    assert "Free space" in problem
    assert "NF2FF" in problem


def test_valid_hdf5_is_accepted(tmp_path) -> None:
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "ok.h5"
    with h5py.File(path, "w") as handle:
        handle.create_dataset("Mesh/x", data=np.arange(10, dtype=float))
    assert check_hdf5_file(path) is None


def test_describe_unknown_error_keeps_the_message() -> None:
    text = describe_hdf5_error("x.h5", RuntimeError("permission denied"))
    assert "x.h5" in text
    assert "permission denied" in text
