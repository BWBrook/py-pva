# Engineering log — 2025-12-14 — Config reference page

## Change

- Added a practitioner-facing config reference page: `docs/config_reference.md`.
- Linked it into the MkDocs navigation (`mkdocs.yml`).

## Verification

- Built docs successfully: `uv run mkdocs build --strict` (output: `site/`).
- Rebuilt PI review zip snapshot to include this change: `py-pva_pi-review_2025-12-14.zip`.

## Next

- Expand practitioner docs with an “interpretation guide” for `summary.json` outputs (quasi-extinction probability, time-to-quasi-extinction, choosing `q_threshold`).
