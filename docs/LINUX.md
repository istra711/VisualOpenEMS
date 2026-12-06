# Running VisualopenEMS on Linux

VisualopenEMS is a Python/Qt/VTK desktop application. It runs natively on
Linux, but there is **no Linux release asset**: the `VisualopenEMS.exe` in the
Releases is a Windows build and cannot run on Linux (Wine is not supported).

Run it from source or build a native PyInstaller binary. WSL works for the
Python part in principle, but Qt, VTK and OpenGL need a real X11/Wayland
session; a native desktop is the reliable path.

This guide uses Ubuntu/Debian package names. The equivalent Fedora and Arch
packages are listed in [System packages](#system-packages).

---

## Quick start (Ubuntu/Debian)

> If you already ran `pip install` and got
> `error: externally-managed-environment`, read
> [Why pip refuses to install](#why-pip-refuses-to-install) first. The short
> answer: install everything into the project `.venv`, never into the system
> Python.

```bash
# 1. System libraries for Qt 6, OpenGL and building Python extensions
sudo apt update
sudo apt install -y git build-essential python3 python3-venv python3-dev \
  libgl1 libglib2.0-0 libegl1 libxkbcommon-x11-0 libxcb-cursor0 \
  libxcb-xinerama0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
  libxcb-randr0 libxcb-render-util0 libxcb-shape0 libx11-xcb1 \
  libdbus-1-3 libfontconfig1

# 2. Project and isolated Python environment
git clone --recurse-submodules https://github.com/istra711/VisualOpenEMS.git
cd VisualOpenEMS
bash install_linux.sh
source .venv/bin/activate

# 3. openEMS / CSXCAD (needed for meshing and simulation) - see below
# 4. Start the GUI; meshing/simulation need step 3, editing does not
python main.py
```

`install_linux.sh` creates `.venv`, upgrades pip and installs
`requirements.txt` and the bundled easyMesh. It deliberately does **not**
install openEMS/CSXCAD; choose one of the two routes in
[openEMS and CSXCAD](#openems-and-csxcad).

The GUI itself starts without openEMS (the imports are lazy). Without the
openEMS/CSXCAD Python modules you can open projects and edit geometry, but
**Build CSX + Mesh** and **Run Simulation** will fail.

---

## Why pip refuses to install

```text
error: externally-managed-environment

× This environment is externally managed
```

This is [PEP 668](https://peps.python.org/pep-0668/). Debian, Ubuntu, Fedora
and others mark their system Python as read-only for pip so that `apt`/`dnf`
and locally installed packages cannot break each other. The error means **pip
is running outside the project venv**, usually because

- the venv was not created with `python3 -m venv .venv`, or
- it was not activated in this terminal, or
- the command used `pip` from `/usr/bin` instead of `python -m pip` from the
  venv.

Check the interpreter before installing:

```bash
cd VisualOpenEMS
source .venv/bin/activate

which python
# expected: /home/<user>/VisualOpenEMS/.venv/bin/python

python -m pip --version
# expected: ... from /home/<user>/VisualOpenEMS/.venv/lib/python3.x/site-packages
```

Rules for this project:

- **Never** use `sudo pip install`.
- **Never** use `pip install --user` or `--break-system-packages`. They bypass
  the distribution package manager and can break other Python applications.
- Always use `python -m pip ...` after activating `.venv`, or call
  `.venv/bin/python -m pip ...` explicitly.

If the venv does not exist, create it:

```bash
cd VisualOpenEMS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python -m pip install ./third_party/easyMesh4openEMS
```

If this fails with `ensurepip is not available`, the Python venv package is
missing:

```bash
# Debian/Ubuntu
sudo apt install python3-venv python3-full

# Fedora
sudo dnf install python3-pip
```

If `.venv` was created incorrectly, delete **only** `.venv` (it is disposable)
and recreate it:

```bash
rm -rf .venv
python3 -m venv .venv
```

### Python version

Use one interpreter for the GUI and for the openEMS Python bindings.

- Python 3.11 is the version used by the Windows bundle and the best-tested.
- Python 3.10 and 3.12 are supported for a Linux source install. 3.12 is the
  default on Ubuntu 24.04; build the openEMS bindings with that same
  interpreter.
- Python 3.13 is not part of the validated Linux matrix. If your distribution
  only ships 3.13, install 3.12 as well and use it for `.venv`.

The version in the venv is what counts; the system `python3` may be a
different one.

---

## System packages

### Debian / Ubuntu

The quick-start block above covers the GUI. For openEMS/CSXCAD and AppCSXCAD
add the build dependencies from
[openEMS and CSXCAD](#openems-and-csxcad).

### Fedora

```bash
sudo dnf install git gcc gcc-c++ python3 python3-devel python3-pip \
  mesa-libGL libxkbcommon-x11 xcb-util-cursor xcb-util-wm xcb-util-image \
  xcb-util-keysyms xcb-util-renderutil dbus-libs fontconfig
```

### Arch Linux

```bash
sudo pacman -S --needed git base-devel python mesa libxkbcommon-x11 \
  xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms \
  xcb-util-renderutil dbus fontconfig
```

Qt 6 ships most of its own libraries in the PySide6 wheel, but it still needs
the system XCB/OpenGL libraries shown above. Missing ones cause the
`Could not load the Qt platform plugin "xcb"` error at startup.

---

## Clone and install the GUI

```bash
git clone --recurse-submodules https://github.com/istra711/VisualOpenEMS.git
cd VisualOpenEMS
```

The submodule contains the patched easyMesh. If it is empty, fetch it:

```bash
git submodule update --init --recursive
```

Either run the helper:

```bash
bash install_linux.sh
source .venv/bin/activate
```

or do the same steps manually:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python -m pip install ./third_party/easyMesh4openEMS
```

`requirements.txt` pulls PySide6, VTK, numpy, scipy, matplotlib, h5py,
scikit-rf, gerbonara and imageio. The first install downloads several hundred
megabytes.

---

## openEMS and CSXCAD

The GUI uses the **Python bindings** of openEMS and CSXCAD. The generated
`project_run.py` uses the interpreter configured as **Settings → Paths →
Simulation Python**. The bindings must therefore be importable by that exact
interpreter.

### Option A - distribution packages (fast, older)

Debian and Ubuntu 22.04 provide openEMS 0.0.35:

```bash
sudo apt install -y openems python3-openems
```

This is the quickest route, but the package is older than the 0.0.36/0.37 the
application targets, and Ubuntu 24.04 and newer do not ship it reliably. Use
Option B for new simulations or if the packaged bindings fail.

A normal venv does not see system packages. Create it with
`--system-site-packages` so the distribution's `python3-openems` stays
visible:

```bash
cd VisualOpenEMS
rm -rf .venv
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python -m pip install ./third_party/easyMesh4openEMS
```

The helper supports the same mode:

```bash
bash install_linux.sh --system-site-packages
```

Check it:

```bash
python -c "import openEMS, CSXCAD; print(openEMS.__file__, CSXCAD.__file__)"
```

### Option B - build openEMS 0.37 into the venv (recommended)

This is the path for Ubuntu 24.04, Fedora, Arch and for new simulations. The
installer builds the C++ libraries into `~/opt/openEMS-0.37` and installs the
Python bindings into the **currently active venv**.

1. Install the build dependencies:

   ```bash
   # Debian/Ubuntu
   sudo apt install -y build-essential cmake git libhdf5-dev libboost-all-dev \
     libtinyxml-dev zlib1g-dev qtbase5-dev libvtk9-dev libvtk9-qt-dev
   ```

   ```bash
   # Fedora
   sudo dnf install gcc gcc-c++ cmake git python3-devel boost-devel \
     tinyxml-devel hdf5-devel zlib-devel vtk-devel vtk-qt
   ```

2. Activate the VisualopenEMS venv **before** building the bindings:

   ```bash
   cd /path/to/VisualOpenEMS
   source .venv/bin/activate
   ```

3. Clone and build openEMS:

   ```bash
   mkdir -p ~/src
   cd ~/src
   git clone --recursive https://github.com/thliebig/openEMS-Project.git
   cd openEMS-Project

   # Optional: let openEMS install/check its own build dependencies
   ./scripts/install_deps.sh --install --python

   ./update_openEMS.sh "$HOME/opt/openEMS-0.37" --python
   ```

   `update_openEMS.sh --python` detects an active venv and installs CSXCAD and
   openEMS into it. If no venv is active it creates a separate one under
   `~/opt/openEMS-0.37/venv`; that interpreter is then **not** the GUI venv,
   so activate `.venv` first.

4. Verify the bindings from a neutral directory:

   ```bash
   cd /
   /path/to/VisualOpenEMS/.venv/bin/python -c \
     "import openEMS, CSXCAD; print(openEMS.__file__, CSXCAD.__file__)"
   ```

   Do not test inside `openEMS-Project/openEMS/python`; the source tree would
   shadow the installed extension.

AppCSXCAD is built by default and installed as
`~/opt/openEMS-0.37/bin/AppCSXCAD`. It is only needed for **Open in
AppCSXCAD (3D)**; the normal Mesh Viewer and the generated scripts do not use
it.

### Point the GUI at the installation

Start the GUI and open **Tools → Settings… → Paths**:

| Setting | Linux source build (Option B) | Distribution packages (Option A) |
|---|---|---|
| Simulation Python | `/home/<user>/VisualOpenEMS/.venv/bin/python` | `/home/<user>/VisualOpenEMS/.venv/bin/python` |
| openEMS root | `/home/<user>/opt/openEMS-0.37` | `/usr` |
| FreeCADCmd | `/usr/bin/FreeCADCmd` (or `freecadcmd`) | same |
| FreeCAD GUI | `/usr/bin/FreeCAD` (or `freecad`) | same |
| Work dir | `/home/<user>/VisualOpenEMS/work` | same |

**Check simulation environment…** in the same dialog prints the actual
Python/openEMS/CSXCAD versions and module paths. Run it before the first
simulation; it catches a wrong venv immediately.

The same values can be supplied as environment variables:

```bash
export OPENEMS_ROOT="$HOME/opt/openEMS-0.37"
export SIMULATION_PYTHON="$HOME/VisualOpenEMS/.venv/bin/python"
export FREECAD_CMD="$(command -v FreeCADCmd || command -v freecadcmd)"
export FREECAD_GUI="$(command -v FreeCAD || command -v freecad)"
export APPCSXCAD="$OPENEMS_ROOT/bin/AppCSXCAD"

# only needed for a custom prefix; system installs use ldconfig
export LD_LIBRARY_PATH="$OPENEMS_ROOT/lib:$OPENEMS_ROOT/lib64:${LD_LIBRARY_PATH:-}"
```

`FREECAD_CMD` / `FREECAD_GUI` are optional. FreeCAD is only needed for FCStd
and STEP import/export. The Debian/Ubuntu package may install the commands as
`freecadcmd` / `freecad` with lowercase names; point the settings at whichever
exists.

---

## Run from source

```bash
cd /path/to/VisualOpenEMS
source .venv/bin/activate
python main.py
```

Do not run `pip` in this terminal again unless the prompt starts with
`(.venv)`.

After openEMS/CSXCAD are installed, verify the complete stack:

```bash
python tests/verify_imports.py
```

The script reports missing FreeCAD or the openEMS C++ executable as warnings;
missing openEMS/CSXCAD **Python modules** are failures because meshing and
simulation need them.

### Wayland

If the window is empty, the XCB plugin fails, or VTK shows a black view, force
the X11 backend for one start:

```bash
QT_QPA_PLATFORM=xcb python main.py
```

For a persistent choice:

```bash
export QT_QPA_PLATFORM=xcb
```

NVIDIA's proprietary driver is the usual cause of OpenGL problems; the
distribution Mesa driver or `LIBGL_ALWAYS_SOFTWARE=1` can be used to diagnose
it.

### Headless checks

These do not open a window and are useful on a remote/SSH session:

```bash
QT_QPA_PLATFORM=offscreen python tests/verify_imports.py
QT_QPA_PLATFORM=offscreen python tests/mesh_viewer_smoke.py
QT_QPA_PLATFORM=offscreen python tests/project_label_smoke.py
```

`verify_imports.py` reports the Python interpreter, the package versions, the
resolved openEMS binary and the FreeCAD command. openEMS/FreeCAD are reported
as warnings when they are not installed; the Python GUI can still start.

---

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `error: externally-managed-environment` | pip ran against the system Python. `source .venv/bin/activate`, then `python -m pip ...`. Never `sudo pip` or `--break-system-packages`. |
| `No module named venv` / `ensurepip is not available` | `sudo apt install python3-venv python3-full` (Debian/Ubuntu), then recreate `.venv`. |
| `qt.qpa.plugin: Could not load the Qt platform plugin "xcb"` | Missing XCB libraries. Re-run the system-package block; test with `QT_DEBUG_PLUGINS=1`. On Wayland try `QT_QPA_PLATFORM=xcb`, on X11 try `QT_QPA_PLATFORM=wayland`. |
| Window opens but stays black / no 3D view | OpenGL driver problem. Try `LIBGL_ALWAYS_SOFTWARE=1 python main.py`; install `libgl1-mesa-dri`; avoid a broken proprietary driver. |
| `ModuleNotFoundError: No module named 'openEMS'` | The bindings are in a different interpreter. `which python` must be `.venv/bin/python`; run **Check simulation environment…**. In Option A the venv must be created with `--system-site-packages`. |
| `ImportError: libopenEMS.so...: cannot open shared object file` | The C++ prefix is not on the loader path. Set `LD_LIBRARY_PATH="$OPENEMS_ROOT/lib:$OPENEMS_ROOT/lib64"` or install to `/usr/local` and run `sudo ldconfig`. |
| `FreeCADCmd not found` | FreeCAD is optional. Install `freecad` and set the path; Debian may use lowercase `freecadcmd`. |
| `easyMesh` install fails | Install a compiler and Python headers: `sudo apt install build-essential python3-dev`. |
| `PyInstaller not installed` | Activate `.venv` and run `python -m pip install pyinstaller`. |
| `pip` still installs into `~/.local` | A stale `PIP_USER=1` or `--user` in the command. Check `python -m pip config list`; remove `--user` from the command. |
| Settings still contain `C:\...` Windows paths | Delete `app_settings.json` (created on first start) or correct the paths in **Tools → Settings… → Paths**. |
| `Permission denied: build_linux.sh` | The executable bit is not required: run `bash build_linux.sh`. |

If a Qt plugin error persists, install the full Qt runtime dependencies from
your distribution and retry; the PySide6 wheel does not replace them.

---

## Build a native Linux executable

```bash
cd /path/to/VisualOpenEMS
source .venv/bin/activate
python -m pip install pyinstaller
bash build_linux.sh
./dist/VisualopenEMS
```

`build_linux.sh` uses `.venv/bin/python` automatically when it exists. It
bundles the Python GUI and the `app/`, `assets/`, `third_party/easyMesh4openEMS`,
`examples/` and `docs/` trees. It does **not** bundle a system openEMS
installation; the generated scripts still use the Simulation Python configured
in Settings.

A self-contained AppImage/Flatpak is a possible next packaging step, but is
not included yet.

---

## Linux feature matrix

| Feature | Linux readiness |
|---|---|
| GUI, project files, S-Parameters, Antenna, Field Viewer, 3D Design | yes, native Python/Qt/VTK |
| Meshing | yes, after building easyMesh for Linux |
| FDTD simulation | yes, with native openEMS/CSXCAD bindings in the same venv |
| FreeCAD import/export | yes, with `FreeCADCmd` configured |
| CST/Gerber/KiCad/STL import | yes |
| AppCSXCAD | yes, if the binary is in `PATH` or configured |
| Windows `.exe` release asset | not usable on Linux |
| Native binary from `build_linux.sh` | yes, still needs system openEMS for simulation |
