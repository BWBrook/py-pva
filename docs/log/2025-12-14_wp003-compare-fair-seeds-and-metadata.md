# 2025-12-14 — WP-003: Fair comparisons by default for `pva compare`

Work package: WP-003 (docs/roadmap.md)

## Summary

Verified and hardened `pva compare` default seeding behavior for practitioner “fair comparisons”:

- defaults to a shared base seed (common random numbers) even when scenario configs have different seeds
- records `seed_strategy` + `common_base_seed` in `compare_metadata.json`
- supports opt-out via `--independent-seeds` (documented + tested)

## Verification (quality gates)

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -q
```

Result: all green (28 tests).

## Artefact Review Cycle (evidence)

Canonical compare run:

```bash
uv run pva compare \\
  artefacts/compare_fairseed_configs_2025-12-14_v0.3.0.dev1_wp003/scenario_a.yaml \\
  artefacts/compare_fairseed_configs_2025-12-14_v0.3.0.dev1_wp003/scenario_b.yaml \\
  --out artefacts/compare_fairseed_2025-12-14_v0.3.0.dev1_wp003

uv run pva compare \\
  artefacts/compare_fairseed_configs_2025-12-14_v0.3.0.dev1_wp003/scenario_a.yaml \\
  artefacts/compare_fairseed_configs_2025-12-14_v0.3.0.dev1_wp003/scenario_b.yaml \\
  --out artefacts/compare_fairseed_2025-12-14_v0.3.0.dev1_wp003_repeat

diff -qr \\
  artefacts/compare_fairseed_2025-12-14_v0.3.0.dev1_wp003 \\
  artefacts/compare_fairseed_2025-12-14_v0.3.0.dev1_wp003_repeat
```

Result: byte-identical repeat run (no diff output).

## Interpretation notes (sanity)

Inspected:

- `artefacts/compare_fairseed_2025-12-14_v0.3.0.dev1_wp003/plots/risk_over_time.png`
- `artefacts/compare_fairseed_2025-12-14_v0.3.0.dev1_wp003/compare_metadata.json`

What I saw:

- `compare_metadata.json` reports `seed_strategy: derived_common_seed` and a single `common_base_seed`, despite the
  scenario configs having different `simulation.seed` values. This is the intended “fair comparison” behavior.
- The risk-over-time curves differ modestly between scenarios, consistent with scenario B using `births_cap`
  density dependence and scenario A using `posthoc_cap`.

## Docs

- `docs/config_reference.md` now documents `compare_metadata.json` and the seeding strategy/opt-out behavior.
