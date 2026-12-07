"""Simulator-log category classifier (app.log_filter)."""

from __future__ import annotations

from app.log_filter import (
    ALL_CATEGORIES,
    CAT_ENGINE,
    CAT_ERROR,
    CAT_STATUS,
    CAT_WARNING,
    CATEGORIES,
    classify_line,
    classify_message,
)


def test_categories_are_unique_and_complete() -> None:
    keys = [key for key, _label, _tip in CATEGORIES]
    assert keys == list(ALL_CATEGORIES)
    assert len(set(keys)) == len(keys)
    assert set(keys) == {CAT_ERROR, CAT_WARNING, CAT_STATUS, CAT_ENGINE}


def test_timestep_progress_is_engine_output() -> None:
    line = (
        "[@        4s] Timestep:         1000 || Speed:   58.6 MC/s "
        "(4.286e-03 s/TS) || Energy: ~2.73e-21 (- 0.00dB)"
    )
    assert classify_line(line) == CAT_ENGINE


def test_engine_setup_dump_is_engine_output() -> None:
    assert classify_line('  "start_frequency": 2200000000.0,') == CAT_ENGINE
    assert classify_line("Primitive Count \t: 6") == CAT_ENGINE
    assert classify_line("Timestep (s)\t\t: 9.25552e-14") == CAT_ENGINE
    assert classify_line("---  Engine::SortExtensionByPriority() ---") == CAT_ENGINE
    assert classify_line("-----------------------------------------") == CAT_ENGINE
    assert classify_line("Type: Parallel") == CAT_ENGINE


def test_mesh_setup_json_block_is_engine_output() -> None:
    block = 'Mesh setup: {\n  "start_frequency": 2.2e9,\n  "x": [\n    1.0,\n  ]\n}'
    assert classify_message(block) == CAT_ENGINE


def test_warning_marker_wins_over_engine_content() -> None:
    line = (
        "[@ 13m47s] [WARNING] energy_vs_criteria: energy reached -32.1 dB, "
        "the requested end criteria (-32 dB) was not met"
    )
    assert classify_line(line) == CAT_WARNING


def test_plain_warning_and_max_timesteps_warning() -> None:
    assert classify_line("WARNING: NF2FF center is off by 1.86") == CAT_WARNING
    assert (
        classify_line(
            "RunFDTD: Warning: Max. number of timesteps was reached before "
            "the end-criteria"
        )
        == CAT_WARNING
    )
    # The setup line is not a warning; it only announces the limit.
    assert (
        classify_line(
            "Max. number of timesteps: 120000 ( --> 7.6 * Excitation signal length)"
        )
        == CAT_ENGINE
    )


def test_errors_and_benign_error_words() -> None:
    assert classify_line("[ERROR] engine_error: boom") == CAT_ERROR
    assert classify_line("Run failed to start: access violation") == CAT_ERROR
    assert classify_line("Traceback (most recent call last):") == CAT_ERROR
    assert classify_line("Error tolerance: 1e-6") == CAT_STATUS
    assert classify_line("No error") == CAT_STATUS
    assert classify_line("errors: 0") == CAT_STATUS


def test_convergence_and_results_stay_status() -> None:
    assert (
        classify_line(
            "RunFDTD: end-criteria of -30.00dB reached after 125500 "
            "timesteps (-32.31dB)"
        )
        == CAT_STATUS
    )
    assert classify_line("Simulation started") == CAT_STATUS
    assert classify_line("Wrote Touchstone: C:\\x\\sparams.s1p") == CAT_STATUS
    assert classify_line("S-param outputs: {'json': 'x'}") == CAT_STATUS


def test_message_with_warning_is_not_hidden_as_engine() -> None:
    block = "--- Step: check ---\n[WARNING] grading_jump: Axis x\nmore"
    assert classify_message(block) == CAT_WARNING


def test_empty_message_is_status() -> None:
    assert classify_message("") == CAT_STATUS
    assert classify_message("   \n\t\n") == CAT_STATUS
