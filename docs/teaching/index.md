# Teaching pack (offline labs)

This section provides teaching-ready materials that can be run **offline** for:

- undergraduate/graduate ecology classes,
- short conservation training workshops,
- internal lab onboarding.

Design goals:

- minimal setup (one environment bootstrap + a few commands),
- qualitative learning outcomes (not “match this exact number”),
- reproducible runs via fixed seeds (numeric outputs deterministic on a given machine).

## Labs

- **Lab 1:** Deterministic vs stochastic dynamics
- **Lab 2:** Parameter sweep and “what lever matters”
- **Lab 3:** Metapopulation persistence (dispersal vs no dispersal)
- **Lab 4:** Management actions and audit trails (event logs)

## Pre-generated artefacts

For offline teaching, pre-generated artefacts may be included in PI review bundles under:

- `artefacts/teaching/`

You can regenerate them with:

```bash
uv run python scripts/run_teaching_pack_v1.py --out artefacts/teaching --overwrite
```

## Glossary

See `docs/teaching/glossary.md` for definitions of terms as used in **py-pva**.

