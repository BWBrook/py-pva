# 2026-12-23 — Engine Changes for the Guided Builder

Four changes the browser builder needs before its screens are designed. See `docs/decisions.md` for the threshold rule.

## Effect on results

`example_params.yaml` (100 replicates, 100 years, threshold 50), before and after:

| | Before | After |
| --- | --- | --- |
| Ever at or below the threshold | 0.90 | 0.91 |
| At or below the threshold in year 100 | 0.90 | 0.85 |
| Mean abundance in year 100 | 12.3 | 23.0 |

Mean abundance rises because replicates below the threshold used to be written as zeros. The small change in risk comes
from trimming to carrying capacity without adding animals.

Woodhen uses a threshold of zero, so only the trimming changes it. Extinction by year 40 with 2,000 replicates:

| Scenario | Before | After |
| --- | --- | --- |
| No management | 0.598 | 0.546 |
| Pig control | 0.371 | 0.371 |
| Captive breeding + pig control | 0.005 | 0.004 |

The study bundle has a new revision, `75f74bf8`, which records these figures and supersedes `f1390237`.

## Checks

- Keeping replicates running left the Woodhen extinction counts unchanged; they moved only after the trimming change.
- `expected_growth_rate` matches a large simulated population without chance, for both birth timings.
- Every setting in every example and Woodhen config was replaced in turn with seven wrong values. None produced a raw
  Python error.
- No NaNs or negative counts in the example output, and totals stay within the carrying capacity.

## Limits

- `expected_growth_rate` covers single populations only.
- Management actions keep running in replicates that are already extinct, so a release can re-establish a population.
