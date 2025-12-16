from __future__ import annotations

import json
from pathlib import Path

from pypva import cli
from pypva.io.read import read_run_outputs


def _fixture_dir() -> Path:
    return Path(__file__).parent / "fixtures" / "outputs" / "run_v0"


def test_read_run_outputs_supports_legacy_v0_folder() -> None:
    result = read_run_outputs(_fixture_dir())
    assert int(result.metadata.output_schema_version) == 0
    assert float(result.summary.get("quasi_extinction_probability", -1.0)) == 0.0


def test_cli_report_can_upgrade_missing_derived_files(tmp_path: Path) -> None:
    out_dir = tmp_path / "report_out"
    cli.main(["report", str(_fixture_dir()), "--out", str(out_dir)])

    meta = json.loads((out_dir / "run_metadata.json").read_text(encoding="utf-8"))
    assert int(meta.get("output_schema_version", 0)) >= 1
    assert (out_dir / "risk_by_generation.csv").exists()
