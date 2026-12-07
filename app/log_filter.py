"""Categorise simulator-log messages for the GUI's filter switches.

The simulator log mixes very different things: thousands of routine solver
lines (timestep progress, operator/mesh setup dumps), solver and application
warnings/errors, and the app's own status and result messages.  The GUI keeps
every message in a buffer and shows only the categories whose switch is on.

The module is Qt-free so the classifier can be tested without a GUI.
"""

from __future__ import annotations

import re

CAT_ERROR = "error"
CAT_WARNING = "warning"
CAT_STATUS = "status"
CAT_ENGINE = "engine"

#: ``(key, button label, tooltip)`` in toolbar order.
CATEGORIES: tuple[tuple[str, str, str], ...] = (
    (CAT_ERROR, "Errors", "Errors, failures and crashes"),
    (CAT_WARNING, "Warnings", "Warnings: mesh, convergence, end criteria"),
    (CAT_STATUS, "Status", "Run status, results and application messages"),
    (
        CAT_ENGINE,
        "Simulation",
        "Routine solver output: timestep progress and setup dumps",
    ),
)

#: Keys in display order (handy for settings defaults and tests).
ALL_CATEGORIES: tuple[str, ...] = tuple(key for key, _, _ in CATEGORIES)

_RE_ERROR = re.compile(
    r"\[(?:error|fatal|critical)\]"
    r"|\btraceback\b"
    r"|\b(?:unhandled\s+)?exception\b"
    r"|\bcrash(?:ed|es)?\b"
    r"|\b(?:error|failed|failure)\b",
    re.IGNORECASE,
)

#: Lines that look like errors but are benign engine/app output.
_RE_BENIGN_ERROR = re.compile(
    r"\bno\s+errors?\b"
    r"|\bwithout\s+errors?\b"
    r"|\b0\s+(?:errors?|failures?)\b"
    r"|\berrors?\s*[:=]\s*(?:0(?:\.0*)?|none|no)\b"
    r"|error\s+tolerance"
    r"|\bFullyQualifiedErrorId\b"
    r"|\bNativeCommandError\b"
    r"|\bCategoryInfo\b",
    re.IGNORECASE,
)

_RE_WARNING = re.compile(
    r"\[warning\]"
    r"|\bwarnings?\b"
    r"|\bwarn(?:ed|ing)\b"
    r"|\bnot\s+converged\b"
    r"|\bend[\s-]*criteria\b.*\bnot\s+met\b"
    r"|\bmax(?:imum)?\.?\s+(?:number\s+of\s+)?timesteps\b.*\breached\b",
    re.IGNORECASE,
)

#: Routine openEMS / easyMesh output.  Everything that does not match stays
#: ``status``, so an unrecognised app message is never hidden by accident.
_ENGINE_PATTERNS = (
    re.compile(r"^\[@[^\]]*\]\s*(?:Timestep|Energy|Speed)\b", re.IGNORECASE),
    re.compile(r"^Timestep:\s*\d+"),
    re.compile(r"^Energy:\s*~?"),
    re.compile(r"^Speed:\s*[\d.]+\s*M"),
    re.compile(
        r"^(?:Create FDTD operator|Multithreaded operator|"
        r"Multithreaded engine using|Multithreaded Engine: Best performance)\b",
        re.IGNORECASE,
    ),
    re.compile(r"^FDTD (?:timestep is|simulation size|excitation)\b", re.IGNORECASE),
    re.compile(
        r"^(?:Nyquist rate|Excitation signal length|Max\. number of timesteps|"
        r"Size of (?:Operator|Field-Data)|Timestep method name|"
        r"Nyquist criteria|Excitation Length)\b",
        re.IGNORECASE,
    ),
    re.compile(r"^Timestep \(s\)\s*:"),
    re.compile(r"^Time for \d+ iterations\b", re.IGNORECASE),
    re.compile(r"^Registered easyMesh primitives\b", re.IGNORECASE),
    re.compile(
        r"^(?:min_cellsize|mesh_res|num_lines|max_res|max_cellsize)"
        r"(?:\s+changed)?\s*(?::|$)",
        re.IGNORECASE,
    ),
    re.compile(r"^Mesh setup:\s*\{"),
    re.compile(r"^--- Dump Properties ---"),
    re.compile(r"^DumpType:|^Dump Frequencies:"),
    re.compile(r"^Property #\d+ Type:"),
    re.compile(r"^Primitive (?:Count|#\d+ Type)\s*:"),
    re.compile(r"^Coordinate System\b"),
    re.compile(r"^-- Primitives: --"),
    re.compile(r"^Primary Coord-System\b"),
    re.compile(r"^Mesh Coord-System\b"),
    re.compile(r"^Bounding Box \(Valid\b"),
    re.compile(r"^Transform:"),
    re.compile(r"^(?:Axis-Start|Axis-Stop)\s*:"),
    re.compile(r"^(?:Start|Stop)\s*:\s*-?[\d.]"),
    re.compile(r"^(?:Radius|Direction|Resistance|Capacity|Inductance|Isotropy|Density)\s*:"),
    re.compile(r"^(?:Kappa|Mue_R|Sigma|Epsilon_R)\s*:"),
    re.compile(r"^(?:Type|Enabled|Active directions|Excitation|Weighting|Propagation Dir|Delay)\s*:"),
    re.compile(r"^Type:\s*(?:Parallel|Series)\b"),
    re.compile(r"^Excitation:\s"),
    re.compile(r"^Port feed:"),
    re.compile(r"^openEMS - verbose level"),
    re.compile(r"^\|\s"),
    re.compile(r"^\(C\)\s+\d{4}"),
    re.compile(r"^Used external libraries:"),
    re.compile(
        r"^(?:CSXCAD|hdf5|tinyxml|boost|vtk)\s+--"
        r"|^compiled against:"
        r"|^fparser$"
    ),
    # Operator / engine setup statistics and extension tables.
    re.compile(r"^Operator::"),
    re.compile(r"^Compressing the FDTD operator\b"),
    re.compile(r"^-{2,}\s*Stat: FDTD Operator\s*-{2,}$"),
    re.compile(r"^Dimensions\s*:"),
    re.compile(r"^Background materials\b"),
    re.compile(r"^Number of PEC edges\b"),
    re.compile(r"^in [xyz] direction\b"),
    re.compile(r"^SSE compression enabled\b"),
    re.compile(r"^Unique SSE operators\b"),
    re.compile(
        r"^---\s+(?:Excitation Extension|Mur ABC Extension|"
        r"Series/Parallel Lumped RLC load|Material|Lumped Element Properties|"
        r"Excitation Properties|Engine::SortExtensionByPriority\(\)|"
        r"Dump Properties)\s+---$"
    ),
    re.compile(r"^(?:Voltage|Current) excitations\b"),
    re.compile(r"^Active (?:direction|cells)\b"),
    re.compile(r"^Creation time for operator\b"),
    re.compile(r"^Create FDTD engine\b"),
    re.compile(r"^#\d+: "),
    re.compile(r"^Setting up processing\.\.\."),
    re.compile(r"^openEMS::SetupProcessing\b"),
    re.compile(r"^Running FDTD engine\b"),
    re.compile(r"^-{2,}$"),
    re.compile(r'^"[^"]+"\s*:'),
    re.compile(r"^[\[\]{},]+$"),
    re.compile(r"^(?:true|false|null),?$"),
    re.compile(r"^-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?,?$"),
    re.compile(r'^"(?:[^"\\]|\\.)*",?$'),
)


def _is_error(text: str) -> bool:
    return bool(_RE_ERROR.search(text)) and not _RE_BENIGN_ERROR.search(text)


def _is_warning(text: str) -> bool:
    return bool(_RE_WARNING.search(text))


def _is_engine(text: str) -> bool:
    return any(pattern.search(text) for pattern in _ENGINE_PATTERNS)


def classify_line(line: str) -> str:
    """Return the category of one log line (``error`` … ``engine``)."""
    stripped = line.strip()
    if not stripped:
        return CAT_STATUS
    # Engine dumps indent continuation lines with tabs; app messages do not.
    if line.startswith("\t") and not _is_error(stripped) and not _is_warning(stripped):
        return CAT_ENGINE
    if _is_error(stripped):
        return CAT_ERROR
    if _is_warning(stripped):
        return CAT_WARNING
    if _is_engine(stripped):
        return CAT_ENGINE
    return CAT_STATUS


def classify_message(message: str) -> str:
    """Return the category of a (possibly multi-line) log message.

    A single warning/error anywhere in the block wins, so a report block that
    contains a warning is never hidden together with routine solver output.
    """
    categories = [
        classify_line(line) for line in message.splitlines() if line.strip()
    ]
    if CAT_ERROR in categories:
        return CAT_ERROR
    if CAT_WARNING in categories:
        return CAT_WARNING
    return categories[0] if categories else CAT_STATUS
