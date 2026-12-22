# Model assumptions and validation

This page documents:

- key modeling assumptions in the current engine, and
- what the validation tests do (and do not) establish.

The goal is *scientific credibility through transparency*: py-pva should be easy to audit and hard to misuse.

## Model assumptions (current scope)

### Discrete-time, age-structured, two-sex bookkeeping

- The model is **discrete-time** with integer-valued counts.
- State is tracked as age-class arrays for **females** and **males**.
- The final age class is a **plus-group** (survivors remain in that class).

### Order of events within a time step

Within one generation step, the engine applies:

1. **Management actions** (optional; harvest/supplementation/translocation) at the start of the time step
2. **Time-step modifiers** (optional):
   - time trends (`model.trends`)
   - catastrophe pre-demography multipliers (`model.catastrophe.events[*].*_multiplier`)
3. **Demography**:
   - density dependence and Allee effects (optional; implemented as per-step multipliers on survival/fertility)
   - environmental stochasticity (optional; `simulation.env_noise`, including correlation when configured)
   - survival/transition (individuals shift forward one class, with a plus-group at the end)
   - reproduction (births from females in reproductive classes/stages; limited by males if `mating_system: monogamous`)
4. **Catastrophe post-demography mortality** (optional; `mortality_rate` applied after demography)
5. **Carrying capacity** enforcement (optional, strict `total <= K` at end of the step, or `<= K` over
   `carrying_capacity_classes` when set)

This ordering is important when comparing py-pva outputs to “Leslie matrix” or other projection models. In particular,
reproduction is applied using the **post-survival** age structure (a post-breeding style census). Set
`birth_timing: before_survival` to use the structure at the start of the step, as `n(t+1) = L n(t)` does.

For metapopulation runs, additional ordering applies:

- habitat updates (enabled/K schedules) occur at the start of the time step (before actions)
- dispersal occurs after demography/catastrophes (including post-demography mortality)
- carrying capacity enforcement occurs after dispersal as a final safeguard

**Indexing note (important):**

- Actions scheduled at `time_step = 0` are applied to the initial state **before** recording `generation = 0`.
- For `time_step = 1..T`, actions are applied at the **start** of that time step (before demography), and
  `generation = time_step` is recorded after demography + any post-demography mortality + carrying-capacity enforcement.

**Trigger note:**

- Triggered actions (`model.actions[*].trigger`) are evaluated at the start of the time step using the **current**
  state (and, for metapopulation runs, after habitat enable/disable updates have been applied for that generation).

### Quasi-extinction definition

py-pva treats a replicate as quasi-extinct when the configured quasi-extinction criterion is met:

`simulation.quasi_extinction` supports thresholds on:

- `total` (female + male),
- `female`, and/or
- `male`,

combined by `criterion: any|all` (default: `any`).

Notes:

- If the initial population is already at/below the threshold, the replicate is quasi-extinct at **generation 0**.
- After quasi-extinction, exported trajectories are padded with zeros for the remaining time steps.

### Stochasticity sources

py-pva supports conceptually distinct sources of stochasticity:

- **Demographic stochasticity** (`simulation.demo_noise`): binomial survival, Poisson births.
- **Environmental stochasticity** (`simulation.env_noise`): multiplicative Normal noise on vital rates each time step.
  - optional covariance among classes via `model.vital_rates.env_correlation`
  - optional synchrony across patches via `model.metapopulation.env_correlation`
- **Parameter uncertainty** (`uncertainty.*`): multipliers sampled once per replicate and held constant across time.

See `docs/interpretation.md` for practitioner-focused guidance.

## Validation pack v1 (what we test)

py-pva includes a small but growing validation battery. These tests are not “proof of correctness”, but they are
designed to catch common modeling/software errors and to enforce key invariants.

### Deterministic matrix equivalence (toy model)

In deterministic mode (no demographic noise, no environmental noise), a carefully chosen two-age, two-sex toy model
can be represented as a linear projection:

> `x_{t+1} = A x_t`

The test verifies that one deterministic update of the simulator matches an explicit projection matrix in a case where
all arithmetic remains integer-valued (so rounding does not obscure equivalence).

Why this matters:

- It anchors the implementation to a familiar PVA toolchain (matrix projection) for a limiting case.
- It increases confidence that survival/aging/reproduction bookkeeping is internally consistent.

### Edge-case sanity battery

The test suite includes checks for common edge cases:

- `time_steps = 0` produces a valid run with only generation 0 recorded.
- initial population already meeting the quasi-extinction criterion is treated as quasi-extinct at generation 0.
- catastrophe event with `probability = 1` and `mortality_rate = 1` drives population to zero at generation 1.
- initial population above `K` is strictly bounded after the first update (`total <= K`).

## What validation does NOT guarantee

Even with tests passing:

- The parameterization may be inappropriate for a given species/system.
- Structural assumptions (density dependence form, catastrophe structure, census timing) may not match a study’s
  intended conceptual model.
- Results should not be interpreted as forecasts without calibration/validation against data.

py-pva is intended as an offline-first, reproducible **analysis workbench**. Use it to explore scenarios, sensitivity,
and uncertainty — and document your assumptions.
