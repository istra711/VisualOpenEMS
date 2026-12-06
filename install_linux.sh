#!/usr/bin/env bash
# Create the VisualopenEMS Python environment on Linux.
#
#   bash install_linux.sh
#   bash install_linux.sh --system-site-packages
#
# This script only installs the Python GUI environment and easyMesh.  It does
# NOT install openEMS/CSXCAD (system packages or a source build); see
# docs/LINUX.md for both routes.
set -euo pipefail
cd "$(dirname "$0")"

SYSTEM_SITE=0
INSTALL_EASYMESH=1
GUI_CHECK=1
PYTHON="${PYTHON:-}"

usage() {
  cat <<'EOF'
Usage: bash install_linux.sh [options]

Options:
  --system-site-packages  create .venv so distribution packages such as
                          python3-openems stay visible
  --no-easymesh           do not install third_party/easyMesh4openEMS
  --no-gui-check          skip the offscreen Qt start test
  --python PATH           Python interpreter to use (default: python3.11,
                          python3.12, python3.10 or python3, whichever is
                          found first)
  -h, --help              show this help

Run this from the repository root, or with: bash /path/to/install_linux.sh
EOF
}

die() {
  printf 'ERROR: %s\n' "$1" >&2
  exit 1
}

while [ $# -gt 0 ]; do
  case "$1" in
    --system-site-packages) SYSTEM_SITE=1 ;;
    --no-easymesh) INSTALL_EASYMESH=0 ;;
    --no-gui-check) GUI_CHECK=0 ;;
    --python)
      [ $# -ge 2 ] || die "--python needs a path"
      PYTHON="$2"
      shift
      ;;
    --python=*) PYTHON="${1#--python=}" ;;
    -h|--help)
      usage
      exit 0
      ;;
    *) die "unknown option: $1 (see --help)" ;;
  esac
  shift
done

if [ -z "$PYTHON" ]; then
  for candidate in python3.11 python3.12 python3.10 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      PYTHON="$candidate"
      break
    fi
  done
fi
[ -n "$PYTHON" ] || die "no Python interpreter found (install python3)"
command -v "$PYTHON" >/dev/null 2>&1 || die "Python not found: $PYTHON"

"$PYTHON" - <<'PY'
import sys
version = sys.version_info
if version < (3, 10):
    raise SystemExit(
        "Python %d.%d is too old; VisualopenEMS needs Python 3.10 or newer."
        % version[:2]
    )
if version >= (3, 13):
    print(
        "WARNING: Python %d.%d is newer than the validated range (3.10-3.12)."
        % version[:2]
    )
print("Using Python %d.%d (%s)" % (version[0], version[1], sys.executable))
PY

if [ ! -f third_party/easyMesh4openEMS/pyproject.toml ] && [ "$INSTALL_EASYMESH" = 1 ]; then
  die "third_party/easyMesh4openEMS is missing; run: git submodule update --init --recursive (or use --no-easymesh)"
fi

if [ ! -d .venv ]; then
  venv_args=()
  if [ "$SYSTEM_SITE" = 1 ]; then
    venv_args+=(--system-site-packages)
  fi
  printf 'Creating .venv ...\n'
  if ! "$PYTHON" -m venv "${venv_args[@]}" .venv; then
    cat >&2 <<'EOF'
Could not create .venv.
On Debian/Ubuntu install the venv module first:
    sudo apt install python3-venv python3-full
On Fedora:
    sudo dnf install python3-pip
Then delete .venv and run this script again.
EOF
    exit 1
  fi
elif [ "$SYSTEM_SITE" = 1 ] && ! grep -q '^include-system-site-packages = true' .venv/pyvenv.cfg 2>/dev/null; then
  printf 'WARNING: .venv already exists without --system-site-packages.\n' >&2
  printf '         Distribution openEMS packages will not be visible.\n' >&2
  printf '         Recreate it with: rm -rf .venv && bash install_linux.sh --system-site-packages\n' >&2
fi

VENV_PY=".venv/bin/python"
[ -x "$VENV_PY" ] || die "venv Python is missing: $VENV_PY"

printf 'Installing pip and GUI dependencies (this can take a few minutes) ...\n'
"$VENV_PY" -m pip install --upgrade pip setuptools wheel
"$VENV_PY" -m pip install -r requirements.txt

if [ "$INSTALL_EASYMESH" = 1 ]; then
  printf 'Installing easyMesh4openEMS ...\n'
  "$VENV_PY" -m pip install ./third_party/easyMesh4openEMS
fi

if [ "$GUI_CHECK" = 1 ]; then
  printf 'Checking that Qt starts ...\n'
  if ! QT_QPA_PLATFORM=offscreen "$VENV_PY" - <<'PY'
from PySide6.QtWidgets import QApplication

app = QApplication([])
print("Qt offscreen OK:", app.platformName())
PY
  then
    printf '\nWARNING: Qt could not start its offscreen platform.\n' >&2
    printf 'Install the XCB/OpenGL system packages from docs/LINUX.md, then retry.\n' >&2
  fi
fi

cat <<EOF

Python environment ready: $PWD/.venv

Activate it in every new terminal:
    source .venv/bin/activate

Next: install openEMS/CSXCAD (needed for meshing and simulation) and point
the GUI at this interpreter:
    Simulation Python = $PWD/.venv/bin/python
    openEMS root      = /usr (distro packages) or \$HOME/opt/openEMS-0.37 (source build)

Full instructions include openEMS, FreeCAD, Settings paths and
troubleshooting:
    docs/LINUX.md

Then start the GUI:
    source .venv/bin/activate
    python main.py
EOF
