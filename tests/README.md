# Tests

The main suite is run from the repository root with the WinPython interpreter:

```powershell
python -m pytest tests -q
```

## Release gate

Before a build or release, run:

```powershell
python tools/release_check.py
```

This runs the pytest suite, the critical GUI smokes, the icon size check and
the version/changelog check. If `dist/VisualopenEMS.exe` exists, it also checks
that the EXE contains the current `app/`/`assets/` files and that its SHA-256
matches `VisualopenEMS.exe.sha256`.

For a publishable release, additionally verify the help/tutorial archives and
`SHA256SUMS.txt`:

```powershell
python tools/release_check.py --release
```

`build_exe.py` runs the gate automatically before PyInstaller. Set
`VISUALOPENEMS_SKIP_CHECK=1` only for a quick local build.

## Critical smokes

| Script | Covers |
|---|---|
| `mesh_viewer_smoke.py` | Fill/1:1, editor panel, mesh grid, simulated DPR 1.25 |
| `mainwindow_sparam_smoke.py` | MainWindow layout, hidden log panel, auto-maximize |
| `tree_focus_smoke.py` | tree click focuses the slice; critical-cell source selection; rebuild/multi-selection do not move it |
| `sparam_q_smoke.py` | S-parameter resonance/Q table, accepted-power Q, marker placement and marker/Q bandwidth consistency |

## Legacy / manual

`mesh_port_place_smoke.py` still encodes the pre-dialog-refactor port-placement
flow and is not part of the gate. It remains useful as a manual checklist until
its fake `PortDialog`/signal sequence is updated.
