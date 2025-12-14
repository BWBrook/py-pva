# Decisions

This document records non-trivial or potentially irreversible decisions.
Add a new entry whenever you make a choice that meaningfully constrains future work.

## 2025-12-14 — License

**Decision:** Keep the existing MIT License for the project.
**Rationale:** MIT is already present in the repo and aligns with the stated preference for permissive open-source adoption.

## 2025-12-14 — Package and CLI naming

**Decision:** Use distribution name `py-pva` (project name) and Python import package name `pypva`. Provide CLI command `pva`.
**Rationale:** Hyphens are not valid in import names; `pypva` is short and unambiguous. `pva` is the natural CLI name for practitioners.

## 2025-12-14 — Build and dependency management

**Decision:** Use `pyproject.toml` with `uv` as the primary environment/lock workflow, committing `uv.lock`.
**Rationale:** Deterministic, modern packaging and dependency locking; aligns with preferred stack and offline-first constraints.

## 2025-12-14 — Linting/formatting/type checking

**Decision:** Use `ruff` for formatting and linting; use `mypy` for type checking.
**Rationale:** Fast, widely adopted tooling; matches preferred stack.

## 2025-12-14 — Documentation system

**Decision:** Use MkDocs for docs site generation.
**Rationale:** Simple, readable, and low-friction for maintaining user documentation and reference material.

## Open decisions (to resolve later)

* Config schema versioning strategy (how to migrate configs across versions)
* Whether to keep `pandas` as a required dependency vs optional extra
* Output formats (CSV vs Parquet; single file vs per-replicate files)
