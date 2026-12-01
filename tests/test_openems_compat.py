"""openEMS version compatibility helpers (no Qt, no solver run)."""

from __future__ import annotations

from app.simulation import openems_compat


def test_old_builds_keep_forced_cfl():
    assert openems_compat.needs_forced_cfl_timestep("0.0.36") is True
    assert openems_compat.needs_forced_cfl_timestep("0.0.35") is True


def test_037_uses_engine_timestep():
    assert openems_compat.needs_forced_cfl_timestep("0.37.0") is False
    assert openems_compat.needs_forced_cfl_timestep("0.38.2") is False
    assert openems_compat.needs_forced_cfl_timestep("1.0.0") is False


def test_unknown_version_keeps_conservative_behaviour():
    assert openems_compat.needs_forced_cfl_timestep("") is True
    assert openems_compat.needs_forced_cfl_timestep("dev") is True


def test_installed_version_prefers_the_loaded_module(monkeypatch):
    import sys
    import types

    fake = types.ModuleType("openEMS")
    fake.__version__ = "0.37.0"
    monkeypatch.setitem(sys.modules, "openEMS", fake)
    assert openems_compat.installed_version() == "0.37.0"
    assert openems_compat.needs_forced_cfl_timestep() is False


def test_installed_version_reads_dist_info_next_to_the_package(monkeypatch, tmp_path):
    import sys
    import types

    site = tmp_path / "site-packages"
    pkg = site / "openEMS"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    dist = site / "openems-0.37.0.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: openEMS\nVersion: 0.37.0\n",
        encoding="utf-8",
    )
    fake = types.ModuleType("openEMS")
    fake.__file__ = str(pkg / "__init__.py")
    # simulate the bundle's shadowing metadata: module attr says 0.0.36
    fake.__version__ = "0.0.36"
    monkeypatch.setitem(sys.modules, "openEMS", fake)
    assert openems_compat.installed_version() == "0.37.0"
    assert openems_compat.needs_forced_cfl_timestep() is False


def test_generated_script_uses_the_version_guard(tmp_path):
    from app.models.project import Project
    from app.simulation.script_gen import generate_run_script

    proj = Project.new_default("compat")
    script = generate_run_script(proj, tmp_path / "p.fcsim.json", tmp_path, primitives=[])
    text = script.read_text(encoding="utf-8")
    assert "needs_forced_cfl_timestep()" in text
    assert "FDTD timestep: openEMS >= 0.37 calculates the CFL step" in text
    assert "FDTD.SetTimeStep(" in text  # the < 0.37 fallback is still there
    # APP_ROOT must not shadow the simulation Python's own openEMS/CSXCAD
    assert "sys.path.append(str(APP_ROOT))" in text
    assert "sys.path.insert(0, str(APP_ROOT))" not in text
