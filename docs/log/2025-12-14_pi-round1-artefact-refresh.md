# 2025-12-14 — PI Round 1 Artefact Refresh + ZIP

## Summary

This short session refreshed verifiable artefacts after PI Round 1 hardening updates:

- Updated `docs/roadmap.md` checkboxes to reflect MVP + release-hardening completion.
- Rebuilt wheel/sdist and MkDocs site.
- Re-ran the canonical example and confirmed byte-identical reproducibility.
- Regenerated the PI review ZIP without caches.

## Verification (quality gates)

All local quality gates passed:

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q` (11 passed)
- `uv run mkdocs build --strict`

## Artefacts produced (paths)

- Package build: `dist/py_pva-0.1.0-py3-none-any.whl`, `dist/py_pva-0.1.0.tar.gz`
- Docs build: `site/`
- Canonical example outputs:
  - `artefacts/example_run_2025-12-14/`
  - `artefacts/example_run_2025-12-14_repeat/`
- PI review bundle: `py-pva_pi-review_2025-12-14.zip`

## Sanity / interpretation notes

- Canonical example summary: 96/100 replicates reached quasi-extinction (`q_threshold=50`) with mean time-to-quasi-extinction ~38.95 and median ~34.5.
- Repeat run folder is byte-identical to the first run (`diff -qr` showed no differences), confirming determinism for fixed config+seed.
- Plots are present in both runs; histogram labeling uses quasi-extinction terminology (unless `q_threshold==0`).

## Next steps

- Commit and push the PI Round 1 hardening changes + roadmap updates to `origin/main`.
