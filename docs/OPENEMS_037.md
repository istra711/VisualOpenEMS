# openEMS 0.37 side-by-side with VisualopenEMS

**Status:** VisualopenEMS 0.12.5 (2026-12-03)  
**Scope:** Windows x64; the Python GUI is cross-platform, but the prebuilt EXE is Windows.

VisualopenEMS uses **two openEMS environments** on purpose:

| Purpose | openEMS / CSXCAD | Python | Location |
|---|---|---|---|
| GUI bundle, CSX builder, Mesh Viewer, built-in preview | **0.0.36 / 0.6.3** | 3.11.5 (WinPython, bundled) | inside `VisualopenEMS.exe` / the source checkout |
| FDTD simulation, S-parameters, NF2FF (recommended for new runs) | **0.37.0 / 0.7.0** | 3.13 (`venv313`) | `C:\openEMS-0.37` |

The GUI itself stays on 0.0.36 because its one-file build is Python 3.11. The
**generated `project_run.py` is executed by the external simulation Python**,
so it can use openEMS 0.37. This keeps old projects and the embedded preview
working while new simulations get the 0.37 solver.

## Why a separate Python 3.13 environment?

The official openEMS 0.37 Windows wheels are built for Python 3.13/3.14 and
cannot be installed into the Python 3.11 runtime of the GUI bundle. Install
0.37 into its own `venv313` and select that interpreter as the simulation
Python. The GUI's own Python remains untouched.

## Installation

1. Download the openEMS **0.37.0** and CSXCAD **0.7.0** wheels for Windows x64
   / CPython 3.13 from [openems.de](https://openems.de/).
2. Create the side-by-side environment (example paths):

   ```powershell
   C:\Python313\python.exe -m venv C:\openEMS-0.37\venv313
   C:\openEMS-0.37\venv313\Scripts\python.exe -m pip install --upgrade pip
   C:\openEMS-0.37\venv313\Scripts\python.exe -m pip install `
     C:\openEMS-0.37\CSXCAD-0.7.0-cp313-cp313-win_amd64.whl `
     C:\openEMS-0.37\openEMS-0.37.0-cp313-cp313-win_amd64.whl
   ```

3. Verify the bindings:

   ```powershell
   C:\openEMS-0.37\venv313\Scripts\python.exe -c `
     "import openEMS, CSXCAD; print(openEMS.__version__, CSXCAD.__version__)"
   ```

   The openEMS `0.37` build also needs its native DLLs (`openEMS.dll`,
   `CSXCAD.dll`, `nf2ff.dll`, …). On this machine the `venv313` contains a
   `sitecustomize.py` that sets `CSXCAD_INSTALL_PATH` and the DLL search path
   **only for that venv**, leaving the GUI's global 0.0.36 environment
   untouched. If you create a fresh venv, set these variables (or add the
   0.37 root folder to `PATH`) for the simulation Python.

4. In VisualopenEMS: **Tools → Settings… → Paths**

   | Field | Value |
   |---|---|
   | openEMS root | `C:\openEMS-0.37` |
   | Simulation Python | `C:\openEMS-0.37\venv313\Scripts\python.exe` |

   The GUI bundle and CSX building still use the embedded 0.0.36.
5. Build the mesh and run the simulation as usual. The generated script starts
   with the selected simulation Python and records its version in the log.

To switch back, set **Simulation Python** to the WinPython interpreter and
**openEMS root** to `C:\openEMS`; no project file changes are required.

## What 0.37 changes in the generated run

- **CFL timestep:** openEMS 0.37 calculates its own (smaller) CFL step. The
  generator keeps the engine value on 0.37+ and only forces the conservative
  step on older builds (`app/simulation/openems_compat.py`). This removes the
  0.37 warning about an oversized explicit timestep.
- **Field dumps:** 0.37 stores a frequency dump as one complex
  `FieldData/FD/f0` dataset; 0.0.36 uses `f0_real`/`f0_imag`. The Field
  Viewer, VTK export and Poynting helper accept both layouts.
- **Package isolation:** generated scripts add the bundle root to `sys.path`
  but read the openEMS/CSXCAD version from the selected environment's own
  `dist-info`, so the bundle's 0.0.36 metadata cannot shadow 0.37.
- **Ports:** openEMS 0.37 adds the cylindrical-aware CoaxialPort. VisualopenEMS
  cylindrical meshes still use the restrictions documented in the user guide
  (ports/NF2FF have their own checks).
- **MPI:** the MPI engine was removed in openEMS 0.37.0; choose a supported
  local engine (`basic`, `sse`, `multithreaded`, …).

## Validation on this machine (2026-12-01)

| Project | 0.37.0 wall / solver | 0.0.36 wall / solver | Speed-up | S-parameters |
|---|---:|---:|---:|---|
| Patch antenna 2.45 GHz | 191.7 s / 188.2 s | 317.5 s / 314.4 s | **1.66×** | consistent |
| Wilkinson divider | — | — | **1.8–2.1×** | consistent |
| Hairpin band-pass | — | — | **1.8–2.1×** | consistent |

The gain comes mainly from the larger 0.37 timestep (`0.483 ps` vs the forced
`0.279 ps` on the patch example), not from a faster per-cell kernel. A real
MSL two-port and an NF2FF run on 0.37.0 were also verified.

## Related documents

- [README — Requirements and installation](../README.md#requirements)
- [German guide — openEMS 0.36/0.37](ANLEITUNG_DE.md#31-openems-0036-und-037-side-by-side)
- [English guide — openEMS 0.36/0.37](ANLEITUNG_EN.md#31-openems-0036-and-037-side-by-side)
- [Changelog — 0.37 compatibility](../CHANGELOG.md)
