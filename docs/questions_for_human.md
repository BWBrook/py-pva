# Questions for the human maintainer

These are non-blocking questions that would improve alignment. Defaults have been assumed where possible.

1. **Time-step terminology**: Should the primary time step be communicated as “years”, “generations”, or a neutral “time steps”?
   Default assumed: “time steps” internally, allow CLI alias “years” for user friendliness.

2. **Quasi-extinction definition**: Is quasi-extinction evaluated on total population only, or should users optionally specify sex-specific thresholds (e.g., females <= X)?
   Default assumed: total population threshold (current behavior).

3. **Required MVP outputs**: For practitioners, which outputs are most important in v0.1.0?

   * quasi-extinction probability
   * median time to quasi-extinction
   * probability of falling below threshold by year T
   * trajectories summary (mean/quantiles)
     Default assumed: quasi-extinction probability + mean/median time + trajectories export.

4. **Default density dependence**: Is proportional scaling to carrying capacity acceptable as the MVP density feedback, or do you want a different default (e.g., reduced reproduction vs survival)?
   Default assumed: keep proportional scaling for MVP; add alternatives in Beta.

5. **Model scope preference**: Should MVP remain strictly age-structured, or is stage-structured (Lefkovitch) a priority early?
   Default assumed: keep age-structured for MVP.
