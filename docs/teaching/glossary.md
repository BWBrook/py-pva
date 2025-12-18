# Glossary (py-pva semantics)

This glossary defines key terms as used in py-pva. In PVA practice, different tools sometimes use different wording,
so we aim to be explicit.

## Time step (“year” by default)

- **Internal:** the simulator advances in discrete **time steps** (`t = 0..T`).
- **User-facing label:** by default, time steps are labeled **years** via `simulation.time_step_unit: years`.
- The unit label affects plots and tables only; it does not change the mathematics.

## Quasi-extinction

py-pva’s primary “risk” endpoint is **quasi-extinction**, not necessarily biological extinction.

- Quasi-extinction is triggered when the configured threshold rule is met, e.g. `total <= 50`.
- The threshold is configured in `simulation.quasi_extinction`.
- Once a replicate crosses the threshold, it is treated as an “absorbing” event for the risk-over-time curve.

If the threshold is exactly 0 (and only total is used), this corresponds to literal extinction in the model.

## Demographic stochasticity (“demo noise”)

Randomness due to discrete individuals:

- survival/transition and births are sampled stochastically when `simulation.demo_noise: true`.

## Environmental stochasticity (“env noise”)

Random year-to-year variation in mean vital rates:

- applied each time step when `simulation.env_noise: true`.

## Epistemic uncertainty (“parameter uncertainty”)

Uncertainty about the *true* mean vital rates (and/or K), represented as per-replicate multipliers sampled once and held
constant through time:

- configured under `uncertainty.*`
- distinct from environmental stochasticity.

## Carrying capacity (K)

The carrying capacity is an upper bound on total population size:

- when K is configured, py-pva enforces a strict `total <= K` safeguard.

Density dependence controls *how* density feedback is applied (`model.population.density_dependence`), but the final
bound remains strict for safety/auditability.

## Metapopulation

A set of patches (subpopulations) connected by dispersal:

- configured under `model.metapopulation`
- outputs include patch trajectories, occupancy, and per-patch risks.

## Dispersal

Movement between patches:

- configured via emigration probabilities and a destination matrix in `model.metapopulation.dispersal`.

## Catastrophe

Low-probability, high-impact events:

- configured under `model.catastrophe.events`
- can be local or regional (affect multiple patches together).

## Management action

An intervention applied on a schedule or via triggers:

- configured under `model.actions`
- actions write an auditable event log (`interventions_applied.csv`).

