from __future__ import annotations

from pathlib import Path


def test_workbench_ui_keeps_provisional_boundary_and_scenario_horizons() -> None:
    source = (Path(__file__).parents[1] / "src" / "pypva" / "workbench" / "ui.py").read_text(
        encoding="utf-8"
    )
    for text in [
        "LOCKED",
        "PROVISIONAL",
        "Calibration / reconstruction",
        "Not independent validation",
        "Canonical reference translation",
        "Within-model sensitivity comparison",
        "Only one field is editable",
        '"horizon": "5 years"',
        '"horizon": "75 years"',
        "Population median with simulated-replicate 2.5th",
    ]:
        assert text in source


def test_workbench_entrypoint_is_localhost_and_no_open() -> None:
    source = (Path(__file__).parents[1] / "src" / "pypva" / "workbench" / "cli.py").read_text(
        encoding="utf-8"
    )
    assert 'host="127.0.0.1"' in source
    assert '"--no-open"' in source
    assert '"pva-workbench"' in source
