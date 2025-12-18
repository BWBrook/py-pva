# 2) Manager workflow: shareable reports (PDF + HTML) without re‑simulating

## Goal

Produce a manager-friendly report from an existing run folder:

- **PDF**: one file you can email or attach to a memo.
- **HTML**: a static folder that can be zipped and shared (no server needed).

Key principle: reporting should be possible **without re-running** the simulation.

## Config used

- `examples/cookbook/baseline_single.yaml`

## One command

First run the simulation (see vignette 1), then produce reports from the run folder:

```bash
pva pdf results/cookbook/01_quickstart --out results/cookbook/02_report.pdf --overwrite
```

*(Optional HTML pack)*:

```bash
pva html results/cookbook/01_quickstart --out results/cookbook/02_report_html --overwrite
```

## What to inspect

- `results/cookbook/02_report.pdf`
  - includes assumptions/config excerpt, key metrics table, risk-over-time excerpt, and plots
- `results/cookbook/02_report_html/index.html`
  - embeds plots and key tables for quick scanning

## Interpretation (what this means)

- If someone can only open a PDF, they can still see the headline risk metrics and basic plots.
- If someone can open HTML, they can explore tables without installing Python.
- For long-lived studies, the **run folder** is the durable artefact; reports are derived views.

