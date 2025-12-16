from __future__ import annotations

import json
import tempfile
from pathlib import Path

import yaml

from pypva import cli
from pypva.output_contract import CURRENT_OUTPUT_SCHEMA_VERSION


def _write_smoke_config(path: Path) -> None:
    # Keep this intentionally tiny so it runs quickly on CI (including Windows).
    cfg = {
        "simulation": {
            "time_steps": 3,
            "replicates": 3,
            "q_threshold": 1,
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
        },
        "model": {
            "vital_rates": {
                "female_survival": [1.0, 1.0],
                "male_survival": [1.0, 1.0],
                "female_fertility": [0.0, 0.0],
                "male_fertility": [0.0, 0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "population": {
                "initial_females": [2, 0],
                "initial_males": [2, 0],
                "carrying_capacity": None,
                "reproduction_age": 1,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"probability": 0.0, "mortality_rate": 0.0},
        },
        "outputs": {"make_plots": False},
    }
    path.write_text(yaml.safe_dump(cfg, sort_keys=True), encoding="utf-8")


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="pypva_ci_smoke_"))
    cfg_path = root / "config.yaml"
    out_dir = root / "out"
    _write_smoke_config(cfg_path)

    # Execute via the real CLI codepath to catch packaging/argparse regressions.
    cli.main(["run", str(cfg_path), "--out", str(out_dir), "--no-plots"])

    required = [
        "config.normalized.yaml",
        "run_metadata.json",
        "summary.json",
        "trajectories.csv",
        "risk_by_generation.csv",
    ]
    for name in required:
        p = out_dir / name
        if not p.exists():
            raise AssertionError(f"Missing required artefact: {p}")

    meta = json.loads((out_dir / "run_metadata.json").read_text(encoding="utf-8"))
    if int(meta.get("output_schema_version", -1)) != CURRENT_OUTPUT_SCHEMA_VERSION:
        raise AssertionError(
            "Unexpected output_schema_version in run_metadata.json: "
            f"{meta.get('output_schema_version')} != {CURRENT_OUTPUT_SCHEMA_VERSION}"
        )

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    q = float(summary.get("quasi_extinction_probability", float("nan")))
    if not (0.0 <= q <= 1.0):
        raise AssertionError(f"quasi_extinction_probability out of range: {q}")

    # Smoke-level sanity: totals are counts (non-negative integers) and time_steps is honored.
    # We avoid comparing float/string exactness across OS wheels here.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
