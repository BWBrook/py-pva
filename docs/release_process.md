# Release process (1.0 stabilization line)

This page answers the practical questions a maintainer (or PI) will ask:

- What does “1.0” mean in this repo?
- What is stable vs experimental?
- How do we cut a release candidate (RC) and a final release without guesswork?
- How does `main` continue after 1.0?

This repo follows an **offline-first** philosophy at runtime. Release engineering (PyPI publishing, GitHub Pages) may
use the network, but the *installed package* must not.

For the mechanical checklist, see `docs/release_checklist.md`. This page is the *strategy + semantics*.

---

## 1) Version semantics (PEP 440)

py-pva uses PEP 440 compatible versions:

- Development snapshots on `main`: `X.Y.Z.devN` (example: `0.3.0.dev2`)
- Release candidates: `X.Y.ZrcN` (example: `1.0.0rc1`)
- Final releases: `X.Y.Z` (example: `1.0.0`)

**Policy:** `main` should not claim a non-dev version unless that commit is actually intended to be tagged/published.

---

## 2) Stability tiers (what is stable vs experimental in 1.0)

The point of 1.0 is not “no new features ever”. It is a promise that:

- practitioners can rely on *documented semantics* not changing accidentally, and
- old artefacts (configs and outputs) remain usable across upgrades within a defined window.

### Stable in 1.0

Stable means: covered by docs + tests, and subject to the compatibility policy in `docs/public_api.md` and the output
contract in `docs/output_contract.md`.

- **Library API (stable)**: the symbols explicitly listed in `docs/public_api.md`
  - import path: `import pypva`
  - `pypva.__api_version__` is the contract version for this surface
- **Core CLI workflows (stable)**:
  - `pva run`, `pva compare`, `pva sweep`, `pva gsa`
  - `pva report`, `pva pdf`, `pva html`
- **Config lifecycle support (stable)**: `pva init`, `pva validate`, and
  `pva migrate` support the core workflows.  The v11 schema is canonical;
  migration support for v1–v11 is provided by a frozen internal adapter and
  does not expand the stable API.
- **Plugin interface (stable)**:
  - plugin interfaces are stable contracts
  - the *ecosystem* is optional and not shipped with py-pva

### Experimental in 1.0

Experimental means: present and useful, but **not** a 1.0 compatibility promise yet. These may change across minor
versions without the same migration guarantees as the core.

- **Desktop wrapper**: `pva-desktop` (Tkinter runner/viewer)
- **Project files**: `pva project ...` (multi-scenario studies)
- **GIS ingestion helpers**: `pva gis ...` (offline ingestion spike)
- **Data/estimation helpers**: `pva fit ...` and `pva score ...` (offline utilities)

Rationale: these features are still converging on their own long-lived contracts (e.g., project output contract is a
post‑1.0 hardening item).

The annex is deliberately downstream of the simulation engine.  Experimental
commands may consume stable configs and outputs, but the engine does not depend
on their implementation details.

---

## 3) Release line strategy (branching)

We use a straightforward “release branch” strategy for 1.0:

- `main` is the active development branch.
- `release/1.0` is the stabilization + patch branch for the 1.0 line.

### Cutting `release/1.0`

From a clean `main`:

```bash
git checkout main
git pull
git checkout -b release/1.0
```

### Producing RCs (`v1.0.0rcN`)

All RC commits are made on `release/1.0`.

For `rc1`:

```bash
python scripts/set_version.py 1.0.0rc1
```

Then:

- update `CHANGELOG.md` with `## 1.0.0rc1 — YYYY-MM-DD`
- run the quality gates and build artefacts (see checklist)
- generate acceptance artefacts under `artefacts/` and inspect them
- tag and push:

```bash
git tag -a v1.0.0rc1 -m "v1.0.0rc1"
git push
git push --tags
```

For `rc2`, repeat with `1.0.0rc2`, etc.

### Producing `v1.0.0`

On `release/1.0`:

```bash
python scripts/set_version.py 1.0.0
```

Update changelog (`## 1.0.0 — YYYY-MM-DD`), run the checklist, build/inspect artefacts, then tag:

```bash
git tag -a v1.0.0 -m "v1.0.0"
git push
git push --tags
```

### How `main` continues after 1.0

After tagging `v1.0.0` on `release/1.0`:

- merge `release/1.0` back into `main` (to keep changelog/docs/tag history aligned)
- bump `main` to the next dev version, typically `1.1.0.dev0`:

```bash
git checkout main
git merge --no-ff release/1.0
python scripts/set_version.py 1.1.0.dev0
```

This makes it unambiguous that:

- `1.0.x` patch work lives on `release/1.0`
- `main` is the future `1.1` line

---

## 4) “What commit is 1.0?”

Operationally:

- **the tagged commit** `v1.0.0rcN` or `v1.0.0` is “the release”
- the “release line” is the set of commits reachable from `release/1.0`

This avoids ambiguity when `main` continues to evolve.

---

## 5) Build + verification (required)

See `docs/release_checklist.md` and `docs/workflow.md` for the mandatory verification:

- `ruff` formatting + lint
- `mypy`
- `pytest`
- build wheel + sdist
- build docs site
- canonical artefact runs under `artefacts/` + interpretation notes in `docs/log/`
