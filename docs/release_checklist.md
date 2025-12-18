# Release checklist (1.0 stabilization line)

This checklist defines what must be true before tagging a release candidate (e.g., `v1.0.0rc1`) or a final release
(e.g., `v1.0.0`).

## 1) Decide the release type

- Release candidate: `X.Y.ZrcN` (e.g., `1.0.0rc1`)
- Final release: `X.Y.Z` (e.g., `1.0.0`)

## 2) Versioning + changelog discipline

- Bump version in:
  - `pyproject.toml`
  - `src/pypva/_version.py`
  (helper: `python scripts/set_version.py <version>`)
- Update `CHANGELOG.md`:
  - ensure the top `## Unreleased` section contains only *future* work
  - add a dated release section: `## <version> — YYYY-MM-DD`
  - include any breaking changes and migration notes

## 3) Quality gates (must pass)

Run:

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy`
- `uv run pytest -q`
- `uv run mkdocs build --strict`

CI must be green (Linux/macOS/Windows install+smoke; Ubuntu quality gates).

## 4) Build artefacts (must succeed)

- `uv run python -m build` (wheel + sdist under `dist/`)

Installability smoke (clean env):

- create a clean virtualenv and `pip install dist/<wheel>`
- verify:
  - `python -c "import pypva; print(pypva.__version__)"`
  - `pva --help`

## 5) Artefact Review Cycle (mandatory)

Produce and inspect:

- Docs site build output (`site/`)
- At least one canonical run folder under `artefacts/`:
  - numeric artefacts contain no NaNs/negative counts
  - key plots/tables are interpretable
  - fixed seed + fixed config reproduces numeric outputs
- Manager workflow smoke (end-to-end):
  - `pva init` → `pva run` → `pva report` → `pva pdf` + `pva html`
  - `pva compare` → `pva report` → `pva pdf` + `pva html`

Record interpretation notes in a new entry under `docs/log/` (3–7 bullets).

Helper scripts (recommended):

- `uv run python scripts/run_example_library.py --out artefacts/example_library_run --overwrite`
- `uv run python scripts/run_manager_workflow_smoke.py --out artefacts/<version>_manager_workflow --overwrite`
- `uv run python scripts/run_rc_acceptance.py --out artefacts/<version>_acceptance --overwrite`
  - note: despite the name, this script is used for both RC and final acceptance runs; the output folder carries the
    version label.

## 6) Docs publish recipe (if publishing docs)

py-pva is offline-first at runtime, but publishing docs is optional and network-dependent.

- local build: `uv run mkdocs build --strict`
- GitHub Pages (if configured): `uv run mkdocs gh-deploy --force`
  - verify the published site matches `site/`

## 7) Tagging and pushing

- Ensure the working tree is clean.
- Create a signed (or annotated) tag:
  - `git tag -a v<version> -m "v<version>"`
- Push commits and tags:
  - `git push`
  - `git push --tags`
