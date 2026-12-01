"""Compatibility probes for the installed openEMS Python package."""

from __future__ import annotations


def installed_version() -> str:
    """Version of the openEMS Python package actually imported, or ``""``.

    The onefile GUI bundle ships openEMS 0.0.36 metadata next to its source
    copy.  When a generated script runs with an external 0.37 Python, that
    metadata is still visible through ``PYTHONPATH`` and would win a pure
    ``importlib.metadata`` lookup, although the 0.37 package is imported.
    Read the ``.dist-info`` next to the imported package first, then fall back
    to the module attribute and the global metadata lookup.
    """
    try:
        import openEMS
        from pathlib import Path
    except Exception:  # noqa: BLE001 - no openEMS importable
        openEMS = None
    if openEMS is not None:
        try:
            pkg_dir = Path(openEMS.__file__).resolve().parent
        except Exception:  # noqa: BLE001 - module without a file path
            pkg_dir = None
        if pkg_dir is not None:
            for dist in sorted(pkg_dir.parent.glob("*.dist-info")):
                if not dist.name.lower().startswith("openems-"):
                    continue
                metadata = dist / "METADATA"
                if not metadata.is_file():
                    continue
                for line in metadata.read_text(
                    encoding="utf-8", errors="replace"
                ).splitlines():
                    if line.lower().startswith("version:"):
                        return line.split(":", 1)[1].strip()
        version = getattr(openEMS, "__version__", "")
        if version:
            return str(version)
    try:
        from importlib.metadata import version

        return version("openEMS")
    except Exception:  # noqa: BLE001 - no distribution metadata
        return ""


def needs_forced_cfl_timestep(version: str | None = None) -> bool:
    """True when the run script must force the CFL timestep itself.

    openEMS 0.0.36 labels ``TimeStepMethod=1`` as "Rennings_1" and can pick a
    step above the CFL limit for a thin copper cell. 0.37 computes a correct
    (smaller) step and warns when a larger one is forced, so the engine value
    is kept there. An unknown version keeps the old, conservative behaviour.
    """
    if version is None:
        version = installed_version()
    try:
        parts = str(version).split(".")
        return (int(parts[0]), int(parts[1])) < (0, 37)
    except Exception:  # noqa: BLE001 - unparsable version
        return True


def rect_wg_second_axis_bug() -> bool:
    """True when ``RectWGPort`` builds ``name_PP`` from the *first* axis.

    openEMS 0.0.35 formats the second transverse coordinate with
    ``xyz[self.ny_P]`` instead of ``xyz[self.ny_PP]``, so a mode with ``N > 0``
    (TE01/TE11) varies along the wrong axis. The excitation and the mode-match
    probes then miss the field: the port reports isolation while the power
    physically leaves through that arm. TE10 (``N == 0``) is unaffected.
    """
    try:
        import inspect

        from openEMS.ports import RectWGPort

        src = inspect.getsource(RectWGPort.__init__)
    except Exception:  # noqa: BLE001 - no openEMS, or a rewritten class
        return False
    return "name_PP = '({}-{})'.format(xyz[self.ny_P], self.start[self.ny_P])" in src
