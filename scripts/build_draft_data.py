"""Run the Woodhen variants that the clickable builder draft shows, and write them as JSON.

uv run python scripts/build_draft_data.py design/builder-draft/data.json
"""

from __future__ import annotations

import copy
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from pypva import expected_growth_rate, run
from pypva.config import from_dict
from pypva.genetics import GeneticsState

CONFIGS = Path(__file__).resolve().parents[1] / "studies" / "woodhen" / "configs"
OPTIONS = {"none": "01_no_mgmt", "pigs": "02_pig_control", "captive": "03_captive_pig"}
THRESHOLDS = (0, 10, 20)
LINES = 40


def variant(name: str, *, inbreeding: bool = True, cyclones: bool = True) -> dict[str, Any]:
    data = yaml.safe_load((CONFIGS / f"{OPTIONS[name]}.yaml").read_text(encoding="utf-8"))
    if not inbreeding:
        data["model"]["genetics"] = {"enabled": False}
    if not cyclones:
        data["model"]["catastrophe"] = {}
    return data


def summarise(data: dict[str, Any]) -> dict[str, Any]:
    result = run(from_dict(data))
    totals = np.array([t["total"].to_numpy() for t in result.trajectories])
    middle, low, high = (np.percentile(totals, q, axis=0) for q in (50, 10, 90))
    return {
        "risk": {
            str(n): np.logical_or.accumulate(totals <= n, axis=1).mean(axis=0).round(4).tolist()
            for n in THRESHOLDS
        },
        "median": middle.tolist(),
        "low": low.round().tolist(),
        "high": high.round().tolist(),
        "lines": totals[:LINES].tolist(),
    }


def extinction(data: dict[str, Any]) -> float:
    data["simulation"]["replicates"] = 2000
    return float(run(from_dict(data)).summary["quasi_extinction_probability"])


def changed(what: str, factor: float) -> dict[str, Any]:
    data = copy.deepcopy(variant("pigs"))
    model = data["model"]
    rates = model["vital_rates"]
    if what in {"young", "adult"}:
        ages = [0] if what == "young" else range(1, 7)
        for key in ("female_survival", "male_survival"):
            rates[key] = [v * factor if i in ages else v for i, v in enumerate(rates[key])]
    elif what == "breeding":
        rates["female_fertility"] = [v * factor for v in rates["female_fertility"]]
    elif what == "room":
        model["population"]["carrying_capacity"] = round(140 * factor)
    elif what == "variation":
        rates["env_sd_survival"] *= factor
        rates["env_sd_fertility"] *= factor
    elif what == "cyclones":
        model["catastrophe"]["events"][0]["probability"] *= factor
    elif what == "inbreeding":
        load = model["genetics"]["inbreeding_depression"]
        load["lethal_equivalents_survival"] = [
            v * factor for v in load["lethal_equivalents_survival"]
        ]
        load["b_on_fertility"] *= factor
    return data


def main(out: Path) -> None:
    swings = {
        "young": (0.9, 1.1),
        "adult": (0.9, 1.1),
        "breeding": (0.9, 1.1),
        "room": (0.75, 1.25),
        "variation": (0.75, 1.25),
        "cyclones": (0.5, 2.0),
        "inbreeding": (0.5, 1.5),
    }
    combos = [(o, i, c) for o in OPTIONS for i in (True, False) for c in (True, False)]
    with ProcessPoolExecutor(max_workers=6) as pool:
        runs = pool.map(summarise, [variant(o, inbreeding=i, cyclones=c) for o, i, c in combos])
        base = pool.submit(extinction, variant("pigs"))
        pairs = [(what, factor) for what, both in swings.items() for factor in both]
        moved = list(pool.map(extinction, [changed(*pair) for pair in pairs]))
        results = {f"{o}-{int(i)}{int(c)}": r for (o, i, c), r in zip(combos, runs, strict=True)}
    config = from_dict(variant("none"))
    genetics = config.model.genetics
    survival, fertility = GeneticsState.from_config(
        genetics, initial_census=36
    ).inbreeding_depression_multipliers(genetics.inbreeding_depression, classes=7)
    payload = {
        "runs": results,
        "swing": {
            "base": base.result(),
            **{w: [moved[2 * i], moved[2 * i + 1]] for i, w in enumerate(swings)},
        },
        "growth": {
            "inbred": expected_growth_rate(config),
            "outbred": expected_growth_rate(from_dict(variant("none", inbreeding=False))),
            "survival": np.asarray(survival).round(6).tolist(),
            "fertility": np.asarray(fertility).round(6).tolist(),
        },
    }
    out.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
