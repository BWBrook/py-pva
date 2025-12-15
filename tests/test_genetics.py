from __future__ import annotations

import math

import numpy as np
import pytest

from pypva import run
from pypva.config import ConfigError, from_dict
from pypva.model.sampling import deterministic_multinomial


def _base_single_pop_genetics_config(*, f0: float, time_steps: int) -> dict[str, object]:
    return {
        "schema_version": 9,
        "simulation": {
            "time_steps": int(time_steps),
            "replicates": 1,
            "quasi_extinction": {"criterion": "any", "total": 0, "female": None, "male": None},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
            "time_step_unit": "years",
            "time_step_length": 1.0,
        },
        "model": {
            "structure": {"kind": "age"},
            "trends": {},
            "genetics": {
                "enabled": True,
                "initial_inbreeding_coefficient": float(f0),
                "initial_gene_diversity": None,
                "ne_n_ratio": 1.0,
                "ne_window": 1,
                "external_source": {"inbreeding_coefficient": 0.0, "gene_diversity": 1.0},
                "inbreeding_depression": {"enabled": False},
            },
            "vital_rates": {
                "female_survival": [1.0],
                "male_survival": [1.0],
                "female_fertility": [0.0],
                "male_fertility": [0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "population": {
                "initial_females": [100],
                "initial_males": [100],
                "carrying_capacity": None,
                "density_dependence": "posthoc_cap",
                "reproduction_age": 0,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"events": []},
            "actions": [],
        },
        "outputs": {"make_plots": False},
        "uncertainty": {"enabled": False},
    }


def test_genetics_drift_matches_closed_form_constant_population() -> None:
    """With constant census size and Ne=N, drift follows a closed-form recursion."""
    f0 = 0.2
    cfg = from_dict(_base_single_pop_genetics_config(f0=f0, time_steps=10))
    result = run(cfg)
    assert result.genetics_trajectories is not None

    df = result.genetics_trajectories[0]
    gens = df["generation"].to_numpy(dtype=int)
    f = df["inbreeding_coefficient"].to_numpy(dtype=float)
    gd = df["gene_diversity"].to_numpy(dtype=float)

    # Census is fixed at 200, and ne_n_ratio=1.0 with window=1 => Ne=200.
    ne = 200
    a = 1.0 - (1.0 / (2.0 * float(ne)))

    expected_f = np.array([1.0 - (1.0 - f0) * (a**t) for t in gens], dtype=float)
    expected_gd0 = 1.0 - f0
    expected_gd = np.array([expected_gd0 * (a**t) for t in gens], dtype=float)

    np.testing.assert_allclose(f, expected_f, rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(gd, expected_gd, rtol=0.0, atol=1e-12)

    assert np.all(np.diff(f) >= -1e-15)
    assert np.all(np.diff(gd) <= 1e-15)


def test_genetic_rescue_supplementation_reduces_inbreeding_and_increases_diversity() -> None:
    """A supplementation pulse from a low-F source produces an immediate drop in F."""
    f0 = 0.5
    raw = _base_single_pop_genetics_config(f0=f0, time_steps=6)
    raw["model"]["actions"] = [
        {
            "kind": "supplementation",
            "id": "rescue",
            "at_time_step": 5,
            "max_applications": 1,
            "female_by_class": [100],
            "male_by_class": [100],
            "source_genetics": {"inbreeding_coefficient": 0.0, "gene_diversity": 1.0},
        }
    ]

    cfg = from_dict(raw)
    result = run(cfg)
    assert result.genetics_trajectories is not None
    df = result.genetics_trajectories[0].set_index("generation", drop=True)

    f4 = float(df.loc[4, "inbreeding_coefficient"])
    gd4 = float(df.loc[4, "gene_diversity"])
    f5 = float(df.loc[5, "inbreeding_coefficient"])
    gd5 = float(df.loc[5, "gene_diversity"])

    assert f5 < f4
    assert gd5 > gd4

    # Closed-form check with known sizes:
    # - Census is 200 until the rescue.
    # - At time_step=5, +200 individuals (source F=0, GD=1.0) -> mixed census 400.
    ne_pre = 200
    a_pre = 1.0 - (1.0 / (2.0 * float(ne_pre)))
    f4_expected = 1.0 - (1.0 - f0) * (a_pre**4)
    gd4_expected = (1.0 - f0) * (a_pre**4)
    np.testing.assert_allclose(f4, f4_expected, rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(gd4, gd4_expected, rtol=0.0, atol=1e-12)

    f_mix = (200.0 * f4_expected + 200.0 * 0.0) / 400.0
    gd_mix = (200.0 * gd4_expected + 200.0 * 1.0) / 400.0

    ne_post = 400
    a_post = 1.0 - (1.0 / (2.0 * float(ne_post)))
    f5_expected = 1.0 - (1.0 - f_mix) * a_post
    gd5_expected = gd_mix * a_post
    np.testing.assert_allclose(f5, f5_expected, rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(gd5, gd5_expected, rtol=0.0, atol=1e-12)


def test_inbreeding_depression_reduces_survival_in_selected_class() -> None:
    base: dict[str, object] = {
        "schema_version": 9,
        "simulation": {
            "time_steps": 1,
            "replicates": 1,
            "quasi_extinction": {"criterion": "any", "total": 0, "female": None, "male": None},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
            "time_step_unit": "years",
            "time_step_length": 1.0,
        },
        "model": {
            "structure": {"kind": "age"},
            "trends": {},
            "genetics": {
                "enabled": True,
                "initial_inbreeding_coefficient": 0.5,
                "ne_n_ratio": 1.0,
                "ne_window": 1,
                "external_source": {"inbreeding_coefficient": 0.0, "gene_diversity": 1.0},
                "inbreeding_depression": {
                    "enabled": False,
                    "lethal_equivalents_survival": 2.0,
                    "b_on_fertility": 0.0,
                    "survival_classes": [0],
                    "fertility_classes": None,
                },
            },
            "vital_rates": {
                "female_survival": [1.0, 1.0],
                "male_survival": [1.0, 1.0],
                "female_fertility": [0.0, 0.0],
                "male_fertility": [0.0, 0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "population": {
                "initial_females": [100, 0],
                "initial_males": [0, 0],
                "carrying_capacity": None,
                "density_dependence": "posthoc_cap",
                "reproduction_age": 0,
                "male_birth_prop": 0.5,
            },
            "catastrophe": {"events": []},
            "actions": [],
        },
        "outputs": {"make_plots": False},
        "uncertainty": {"enabled": False},
    }

    cfg_no = from_dict(base)
    res_no = run(cfg_no)
    adults_no = int(res_no.trajectories[0].set_index("generation").loc[1, "female"])
    assert adults_no == 100

    base_dep = dict(base)
    base_dep["model"] = dict(base["model"])  # shallow copy for mypy
    base_dep["model"]["genetics"] = dict(base["model"]["genetics"])  # type: ignore[index]
    base_dep["model"]["genetics"]["inbreeding_depression"] = dict(  # type: ignore[index]
        base["model"]["genetics"]["inbreeding_depression"]  # type: ignore[index]
    )
    base_dep["model"]["genetics"]["inbreeding_depression"]["enabled"] = True  # type: ignore[index]

    cfg_dep = from_dict(base_dep)
    res_dep = run(cfg_dep)
    adults_dep = int(res_dep.trajectories[0].set_index("generation").loc[1, "female"])

    ws = math.exp(-2.0 * 0.5)
    expected = int(deterministic_multinomial(100, np.array([1.0 - ws, ws]))[1])
    assert adults_dep == expected
    assert adults_dep < adults_no


def test_action_source_genetics_requires_genetics_enabled() -> None:
    raw = {
        "schema_version": 9,
        "simulation": {
            "time_steps": 0,
            "replicates": 1,
            "quasi_extinction": {"criterion": "any", "total": 0, "female": None, "male": None},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
            "time_step_unit": "years",
            "time_step_length": 1.0,
        },
        "model": {
            "structure": {"kind": "age"},
            "trends": {},
            "genetics": {
                "enabled": False,
                "initial_inbreeding_coefficient": 0.0,
                "ne_n_ratio": 1.0,
                "ne_window": 1,
                "external_source": {"inbreeding_coefficient": 0.0, "gene_diversity": 1.0},
                "inbreeding_depression": {"enabled": False},
            },
            "vital_rates": {
                "female_survival": [1.0],
                "male_survival": [1.0],
                "female_fertility": [0.0],
                "male_fertility": [0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "population": {
                "initial_females": [10],
                "initial_males": [10],
                "carrying_capacity": None,
                "density_dependence": "posthoc_cap",
                "reproduction_age": 0,
                "male_birth_prop": 0.5,
            },
            "actions": [
                {
                    "kind": "supplementation",
                    "id": "bad",
                    "at_time_step": 0,
                    "max_applications": 1,
                    "female_by_class": [1],
                    "male_by_class": [0],
                    "source_genetics": {"inbreeding_coefficient": 0.0, "gene_diversity": 1.0},
                }
            ],
            "catastrophe": {"events": []},
        },
        "outputs": {"make_plots": False},
        "uncertainty": {"enabled": False},
    }

    with pytest.raises(ConfigError, match="source_genetics requires model\\.genetics\\.enabled"):
        from_dict(raw)


def test_metapop_translocation_moves_genetics_from_donor_patch() -> None:
    raw = {
        "schema_version": 9,
        "simulation": {
            "time_steps": 6,
            "replicates": 1,
            "quasi_extinction": {"criterion": "any", "total": 0, "female": None, "male": None},
            "demo_noise": False,
            "env_noise": False,
            "seed": 123,
            "time_step_unit": "years",
            "time_step_length": 1.0,
        },
        "model": {
            "structure": {"kind": "age"},
            "trends": {},
            "genetics": {
                "enabled": True,
                "initial_inbreeding_coefficient": 0.0,
                "ne_n_ratio": 1.0,
                "ne_window": 1,
                "external_source": {"inbreeding_coefficient": 0.0, "gene_diversity": 1.0},
                "inbreeding_depression": {"enabled": False},
            },
            "vital_rates": {
                "female_survival": [1.0],
                "male_survival": [1.0],
                "female_fertility": [0.0],
                "male_fertility": [0.0],
                "env_sd_survival": 0.0,
                "env_sd_fertility": 0.0,
            },
            "metapopulation": {
                "patches": [
                    {
                        "name": "patch_a",
                        "enabled": True,
                        "population": {
                            "initial_females": [100],
                            "initial_males": [100],
                            "carrying_capacity": None,
                            "density_dependence": "posthoc_cap",
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                        "habitat": {"updates": []},
                    },
                    {
                        "name": "patch_b",
                        "enabled": True,
                        "population": {
                            "initial_females": [5],
                            "initial_males": [5],
                            "carrying_capacity": None,
                            "density_dependence": "posthoc_cap",
                            "reproduction_age": 0,
                            "male_birth_prop": 0.5,
                        },
                        "habitat": {"updates": []},
                    },
                ],
                "dispersal": {
                    "emigration_rate_by_class": [0.0],
                    "destination_matrix": [[1.0, 0.0], [0.0, 1.0]],
                },
                "env_correlation": 0.0,
            },
            "actions": [
                {
                    "kind": "translocation",
                    "id": "move_a_to_b",
                    "at_time_step": 5,
                    "max_applications": 1,
                    "moves": [
                        {
                            "from_patch": "patch_a",
                            "to_patch": "patch_b",
                            "female_by_class": [25],
                            "male_by_class": [25],
                            "strict": True,
                        }
                    ],
                }
            ],
            "catastrophe": {"events": []},
        },
        "outputs": {"make_plots": False},
        "uncertainty": {"enabled": False},
    }

    cfg = from_dict(raw)
    res = run(cfg)
    assert res.patch_genetics_trajectories is not None
    df = res.patch_genetics_trajectories[0].sort_values(["patch", "generation"], kind="stable")
    b = df.loc[df["patch"] == "patch_b"].set_index("generation")
    f4 = float(b.loc[4, "inbreeding_coefficient"])
    f5 = float(b.loc[5, "inbreeding_coefficient"])
    assert f5 < f4
