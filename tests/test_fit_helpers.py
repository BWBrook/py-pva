from __future__ import annotations

import json

import numpy as np
import pandas as pd
import yaml

from pypva import cli
from pypva.fit import LifeTableSpec, fit_life_table
from pypva.mark_recapture import fit_cjs_constant, read_capture_history_csv


def test_fit_life_table_derives_survival_from_lx() -> None:
    spec = LifeTableSpec(
        lx=[1.0, 0.5, 0.25],
        mx=[0.0, 1.0, 0.0],
        plus_group_survival=0.0,
        male_birth_prop=0.5,
    )
    fit = fit_life_table(spec)
    assert fit.female_survival == [0.5, 0.5, 0.0]
    assert fit.lambda_female > 0.0
    stable = np.asarray(fit.stable_age_distribution_female, dtype=float)
    assert stable.sum() > 0.99
    assert stable.max() > 0.0


def test_cli_fit_life_table(tmp_path) -> None:
    in_path = tmp_path / "life_table.yaml"
    in_path.write_text(
        yaml.safe_dump(
            {
                "lx": [1.0, 0.5, 0.25],
                "mx": [0.0, 1.0, 0.0],
                "plus_group_survival": 0.0,
                "male_birth_prop": 0.5,
            },
            sort_keys=True,
        ),
        encoding="utf-8",
    )

    out_dir = tmp_path / "out"
    cli.main(["fit", "life-table", str(in_path), "--out", str(out_dir), "--no-plots"])
    assert (out_dir / "fit_summary.json").exists()
    assert (out_dir / "derived_vital_rates.yaml").exists()
    assert (out_dir / "projection_matrix_female.csv").exists()


def _simulate_capture_histories(
    *,
    individuals: int,
    occasions: int,
    phi: float,
    p: float,
    seed: int,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    h = np.zeros((individuals, occasions), dtype=int)
    alive = np.ones(individuals, dtype=bool)

    # Condition on first capture at occasion 0.
    h[:, 0] = 1

    for t in range(1, occasions):
        alive = alive & (rng.random(individuals) < phi)
        captured = alive & (rng.random(individuals) < p)
        h[captured, t] = 1
    return h


def test_fit_cjs_constant_recovers_reasonable_params() -> None:
    phi_true = 0.8
    p_true = 0.6
    h = _simulate_capture_histories(individuals=500, occasions=8, phi=phi_true, p=p_true, seed=123)

    fit = fit_cjs_constant(h, grid_size=31, epsilon=0.01)
    assert abs(fit.phi - phi_true) < 0.15
    assert abs(fit.p - p_true) < 0.15


def test_cli_fit_mark_recapture(tmp_path) -> None:
    h = _simulate_capture_histories(individuals=200, occasions=6, phi=0.75, p=0.55, seed=321)
    df = pd.DataFrame(h, columns=[f"t{i}" for i in range(h.shape[1])])
    df.insert(0, "id", [f"i{i}" for i in range(h.shape[0])])

    in_path = tmp_path / "capture_history.csv"
    df.to_csv(in_path, index=False)

    out_dir = tmp_path / "out"
    cli.main(
        [
            "fit",
            "mark-recapture",
            str(in_path),
            "--out",
            str(out_dir),
            "--no-plots",
            "--grid",
            "21",
            "--epsilon",
            "0.01",
            "--classes",
            "3",
        ]
    )

    payload = json.loads((out_dir / "mark_recapture_fit.json").read_text(encoding="utf-8"))
    assert payload["method"] == "cjs_constant_grid"
    assert "fit" in payload
    assert (out_dir / "derived_vital_rates.yaml").exists()

    histories2, occasions2 = read_capture_history_csv(in_path)
    assert histories2.shape == h.shape
    assert occasions2[0] == "t0"
