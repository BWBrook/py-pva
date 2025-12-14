# 2025-12-14 — PI Review ZIP Naming (version + git hash)

## Summary

Added a small helper script to make PI review bundles easier to track and harder to confuse:

- New script: `scripts/make_pi_review_zip.sh`
- Output naming now includes both package version and git commit hash.
- A `.sha256` sidecar file is emitted for integrity verification.

## Why this change

Using date-only ZIP names makes it hard to correlate “what changed” between bundles.
Including the version and git hash makes the bundle traceable to a specific code state.

## How to use

From repo root:

```bash
bash scripts/make_pi_review_zip.sh
```

This produces:

- `py-pva_pi-review_v{version}_g{gitsha}_{YYYY-MM-DD}.zip`
- `...zip.sha256`
