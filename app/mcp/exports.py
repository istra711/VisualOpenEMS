"""S-parameter export helpers for the MCP server."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

import numpy as np

_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_basename(name: str | None) -> str:
    text = _INVALID.sub("_", str(name or "sparams")).strip(" .")
    return text or "sparams"


def z0_from_project(project) -> float:
    for port in getattr(project, "ports", []) or []:
        try:
            value = float(getattr(port, "resistance", 50.0) or 50.0)
        except (TypeError, ValueError):
            continue
        if np.isfinite(value) and value > 0:
            return value
    return 50.0


def _arrays(sparams: dict[str, Any]) -> tuple[np.ndarray, list[tuple[str, np.ndarray]]]:
    freq = np.asarray(sparams.get("freq", []), dtype=float)
    keys = sorted(
        key
        for key in sparams
        if re.fullmatch(r"S\d+\d+", str(key))
    )
    columns: list[tuple[str, np.ndarray]] = []
    for key in keys:
        values = np.asarray(sparams[key], dtype=complex)
        if values.size == freq.size:
            columns.append((str(key), values))
    return freq, columns


def write_sparams_json(
    sparams: dict[str, Any],
    out_path: Path | str,
    *,
    z0: float = 50.0,
) -> Path:
    out_path = Path(out_path)
    freq, columns = _arrays(sparams)
    payload: dict[str, Any] = {
        "freq": [float(value) for value in freq],
        "z0": float(z0),
    }
    for key, values in columns:
        payload[key] = {
            "real": [float(value) for value in np.real(values)],
            "imag": [float(value) for value in np.imag(values)],
            "db": [
                float(value)
                for value in 20.0 * np.log10(np.maximum(np.abs(values), 1e-12))
            ],
        }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out_path


def write_sparams_csv(sparams: dict[str, Any], out_path: Path | str) -> Path:
    out_path = Path(out_path)
    freq, columns = _arrays(sparams)
    header = ["freq_Hz", "freq_GHz"]
    for key, _values in columns:
        header.extend([f"{key}_dB", f"{key}_deg", f"{key}_real", f"{key}_imag"])
    rows = []
    for index, frequency in enumerate(freq):
        row: list[Any] = [float(frequency), float(frequency) / 1e9]
        for _key, values in columns:
            value = values[index]
            magnitude = max(abs(complex(value)), 1e-12)
            row.extend(
                [
                    20.0 * np.log10(magnitude),
                    float(np.degrees(np.angle(value))),
                    float(np.real(value)),
                    float(np.imag(value)),
                ]
            )
        rows.append(row)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return out_path
