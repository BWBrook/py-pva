# 2026-07-16 - Python 3.14 baseline publication

## Scope

Closed and published the inherited Python 3.14 migration on Barry's Mac mini. The work was limited to migration
coherence, non-desktop gates, generated artefact inspection, macOS desktop packaging, and this publication record. No
scientific assumptions, model behaviour, public APIs, or dependency declarations were expanded.

The publication guard passed after `git fetch --prune origin`: local `main` and `origin/main` were both at `afd40ad`,
with exactly the inherited migration dirty set.

## Phase A: core validation

The complete tracked and untracked migration diff was reviewed. Active package metadata, CI, bootstrap instructions,
documentation, roadmap, decision record, and logs consistently target Python 3.14. Remaining Python 3.12 references
are dated historical records or frozen fixture metadata. The two changed `except` statements are Python 3.14 syntax
formatting from Ruff, with no intended behavioural change.

The refreshed lock retained 48 package records and the same direct runtime, development, and desktop dependency group
membership. It contained version refreshes plus a one-for-one `ast-serialize` addition and `pytz` removal.

Commands and results:

- `git diff --check`: passed.
- `uv lock --check`: passed; resolved 48 packages.
- `uv sync --frozen --dev --group desktop --python 3.14 --dry-run`: passed; checked 44 packages and would make no
  changes.
- `uv run pva doctor`: passed on CPython 3.14.4 with NumPy 2.4.6, pandas 3.0.3, Matplotlib 3.10.9, and PyYAML 6.0.3.
- `uv run ruff format --check .`: passed; 87 files already formatted.
- `uv run ruff check .`: passed.
- `uv run mypy`: passed; 38 source files checked.
- `uv run pytest -q`: passed; **142 tests passed in 7.14 seconds**.
- `actionlint`: passed.
- `uv run mkdocs build --strict`: passed; the build reported only informational pages omitted from `nav`.
- `uv run python -m build`: built `py_pva-1.1.0.dev0.tar.gz` and
  `py_pva-1.1.0.dev0-py3-none-any.whl`.
- `uv run python scripts/ci_smoke_run.py`: passed with three replicates, base seed 123, and no quasi-extinctions.

## Phase B: original pre-publication macOS desktop bundle

Built with:

```bash
uv run python scripts/build_desktop_bundle.py \
  --out artefacts/py314_desktop_bundle_macos --overwrite
```

Bundle identity:

- Platform: `macos-arm64`.
- Package version: `1.1.0.dev0`.
- Source Git SHA embedded by the builder: `afd40ad`.
- ZIP: `artefacts/py314_desktop_bundle_macos/py-pva_desktop_macos-arm64_v1.1.0.dev0_gafd40ad_2026-07-16.zip`.
- ZIP size: 144,098,362 bytes.

This bundle was built before the publication commit was created. Because the builder records the current `HEAD`, it
embedded the parent commit `afd40ad` rather than the published source commit. It is retained here as original
validation evidence but is superseded as the canonical local macOS bundle by the post-publication correction below.

Actual bundled entrypoint checks:

- `artefacts/py314_desktop_bundle_macos/pyinstaller_dist/pva/pva --help`: passed.
- `artefacts/py314_desktop_bundle_macos/pyinstaller_dist/pva/pva --version`: passed and reported
  `pva 1.1.0.dev0`.
- `artefacts/py314_desktop_bundle_macos/pyinstaller_dist/pva-desktop/pva-desktop --help`: passed.
- `artefacts/py314_desktop_bundle_macos/pyinstaller_dist/pva-desktop.app/Contents/MacOS/pva-desktop --help`: passed.
- The ZIP contains both `pva/pva` and `pva-desktop.app/Contents/MacOS/pva-desktop`.

PyInstaller warned that Windows-only ctypes libraries `user32` and `msvcrt` were unavailable on macOS. These are
expected platform-conditional warnings; both packaged entrypoints launched successfully.

## Post-publication provenance correction

After publication, the canonical local macOS bundle was rebuilt from a clean checkout with local `main`, `HEAD`, and
`origin/main` all at the published source commit `771563f5e88790069c3e48112dbc43936d1e29f6`. The established command
was rerun with overwrite:

```bash
uv run python scripts/build_desktop_bundle.py \
  --out artefacts/py314_desktop_bundle_macos --overwrite
```

Corrected bundle identity:

- Platform: `macos-arm64`.
- Package version: `1.1.0.dev0`.
- `bundle_metadata.json` Git SHA: `771563f`.
- ZIP: `artefacts/py314_desktop_bundle_macos/py-pva_desktop_macos-arm64_v1.1.0.dev0_g771563f_2026-07-16.zip`.
- ZIP size: 144,097,335 bytes.

Exact rebuilt-entrypoint checks:

- `artefacts/py314_desktop_bundle_macos/bundle/pva/pva --help`: passed and displayed the CLI command help.
- `artefacts/py314_desktop_bundle_macos/bundle/pva/pva --version`: passed and reported `pva 1.1.0.dev0`.
- `artefacts/py314_desktop_bundle_macos/pyinstaller_dist/pva-desktop/pva-desktop --help`: passed and displayed the
  desktop wrapper help.
- `artefacts/py314_desktop_bundle_macos/pyinstaller_dist/pva-desktop.app/Contents/MacOS/pva-desktop --help`: passed and
  displayed the desktop wrapper help.

The rebuild again emitted the expected macOS warnings for unavailable Windows-only ctypes libraries `user32` and
`msvcrt`; both desktop entrypoints launched successfully. The Phase A gates, including the 142-test result, and the
scientific artefact observations below remain the original pre-publication validation evidence. No broad test suite
was rerun for this docs-only correction; the clean-commit rebuild and direct packaged-entrypoint checks specifically
correct and verify the canonical bundle's publication provenance.

## Remote CI evidence

[GitHub Actions CI run 29472694745](https://github.com/BWBrook/py-pva/actions/runs/29472694745) was a `push` run for
commit `771563f5e88790069c3e48112dbc43936d1e29f6`, created at `2026-07-16T04:59:23Z`, and completed successfully. All
four jobs completed successfully: `quality` (the workflow's Ubuntu quality job), `Install smoke (ubuntu-latest)`,
`Install smoke (macos-latest)`, and `Install smoke (windows-latest)`. The quality job passed frozen sync, Ruff format
and lint, mypy, pytest, wheel and sdist builds, and MkDocs strict. Each cross-platform install-smoke job passed frozen
sync, import, CLI help, and a tiny smoke run.

## Canonical example

Regenerated with:

```bash
uv run pva run example_params.yaml --out artefacts/py314_example_run --overwrite
```

Observed results:

- All eight required config, metadata, summary, trajectory, risk, and plot files existed and were non-empty.
- The run contained 100 replicates and 10,100 trajectory rows across generations 0 through 100.
- There were no NaNs or negative values in female, male, or total counts, and `total == female + male` for every row.
- Maximum total abundance was 500, matching the configured post-update carrying-capacity cap.
- The risk table contained 101 generations, no NaNs or negative values in the risk metric columns, and ended at a
  quasi-extinction fraction of 0.9.
- The summary reported 90 of 100 replicates quasi-extinct, mean time 41.0444 years, and median time 39.5 years.
- All three PNG plots were non-empty.

`summary.json` contains 16 `NaN` values only in mean, SD, minimum, and maximum statistics for the four disabled
parameter-uncertainty fields. Trajectory counts and active risk metrics contain no NaNs. This is existing inactive-field
representation, not evidence of a failed simulation, but strict JSON interoperability remains a residual concern.

## RC acceptance suite

The script interface was confirmed with `uv run python scripts/run_rc_acceptance.py --help`, then the suite was
regenerated with:

```bash
uv run python scripts/run_rc_acceptance.py \
  --out artefacts/py314_rc_acceptance --overwrite
```

Contract and plausibility observations:

- Run, compare, sweep, GSA, and metapopulation required files were present and non-empty; 30 generated PNG files were
  non-empty.
- All run/scenario/sweep trajectory count tables had no NaNs, negative counts, or female-plus-male identity failures.
  Active risk metric columns also had no NaNs.
- Compare reported baseline risk 0.90 and higher-K risk 0.91. This small reversal is retained as a stochastic outcome,
  not interpreted as a causal claim.
- The K sweep was directionally coherent: quasi-extinction probabilities were 1.00, 0.94, 0.92, and 0.90 for K values
  200, 300, 400, and 500. Observed maxima matched each cap.
- GSA produced 40 complete samples with no NaNs and quasi-extinction probabilities from 0.91 to 1.00. PRCC values were
  +0.356 for environmental survival variability, -0.354 for carrying capacity, and -0.076 for environmental fertility
  variability.
- The 50-replicate metapopulation run had zero quasi-extinctions. At generation 50, all three patches were occupied in
  every replicate; mean occupied patches was 3.0 and the fraction all extinct was 0.0.
- Metapopulation patch trajectories had no NaNs, negative counts, identity failures, or post-initial totals above patch
  carrying capacity. The run recorded 589 catastrophe events and 100 colonisation events.

## Explicit sanity cases

Three ignored configs derived from the canonical example were run through the public CLI under
`artefacts/py314_sanity`:

- Deterministic no-noise: all three replicates were identical at every generation. Mean totals by generation 0 through
  5 were 200, 240, 251, 243, 239, and 229.
- Catastrophe probability 1.0 with mortality rate 0.9: all three replicates followed totals 200, 22, 0, and 0. Three
  `legacy_catastrophe` events were recorded at time step 1, one per replicate.
- Carrying capacity 60 with posthoc cap: generation 0 retained the configured initial total of 200; post-update totals
  were 60, 59, and 55, with no value above 60.

All three sanity outputs contained their required contract files, no count NaNs, no negative counts, and identical
replicates as expected with noise disabled.

## Publication assessment

The Python 3.14 baseline is coherent for local core development, package building, canonical workflows, acceptance
artefacts, a native macOS arm64 desktop bundle rebuilt from the clean published commit, and the successful remote CI
quality and cross-platform install-smoke jobs. Generated artefacts remain ignored and are not part of the publication
commit.

Residual uncertainty:

- The macOS desktop bundle is ad-hoc signed by PyInstaller, not Developer ID signed or notarized.
- Strict consumers may reject the inactive uncertainty-field `NaN` values in `summary.json`.
- Acceptance outputs establish deterministic reproducibility and broad plausibility for the canonical scenarios; they
  do not independently revalidate every scientific assumption in the model.
