from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from pypva import cli


def _write_smallified_init_config(path: Path) -> None:
    # Start from the official template config so this exercise covers `pva init`.
    cli.main(["init", "--out", str(path), "--force"])

    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise SystemExit("init config did not parse as a mapping")

    sim = raw.setdefault("simulation", {})
    if not isinstance(sim, dict):
        raise SystemExit("simulation must be a mapping in init config")
    sim["time_steps"] = 10
    sim["replicates"] = 20
    sim["demo_noise"] = True
    sim["env_noise"] = True
    sim["seed"] = 123

    # Make plots optional; we regenerate them via `pva report` as part of the workflow.
    out_cfg = raw.setdefault("outputs", {})
    if isinstance(out_cfg, dict):
        out_cfg["make_plots"] = False

    path.write_text(yaml.safe_dump(raw, sort_keys=True), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run end-to-end practitioner workflows "
            "(init→run→report→pdf/html; compare→report→pdf/html)."
        )
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("artefacts/wp097_manager_workflow"),
        help="Output folder for the workflow artefacts.",
    )
    parser.add_argument("--overwrite", action="store_true", help="Overwrite output folders.")
    args = parser.parse_args(argv)

    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    # --- init -> run -> report -> pdf/html ---
    cfg_path = out_root / "init_small.yaml"
    _write_smallified_init_config(cfg_path)

    run_dir = out_root / "run"
    cli.main(
        ["run", str(cfg_path), "--out", str(run_dir), "--no-plots"]
        + (["--overwrite"] if args.overwrite else [])
    )
    cli.main(["report", str(run_dir)] + (["--overwrite"] if args.overwrite else []))

    pdf_path = out_root / "run_report.pdf"
    pdf_cmd = ["pdf", str(run_dir), "--out", str(pdf_path)]
    if args.overwrite:
        pdf_cmd.append("--overwrite")
    cli.main(pdf_cmd)

    html_dir = out_root / "run_report_html"
    if args.overwrite and html_dir.exists():
        cli.main(["html", str(run_dir), "--out", str(html_dir), "--overwrite"])
    else:
        cli.main(["html", str(run_dir), "--out", str(html_dir)])

    # --- compare -> report -> pdf/html ---
    cfg_a = out_root / "compare_a.yaml"
    cfg_b = out_root / "compare_b.yaml"

    cfg_a.write_text(cfg_path.read_text(encoding="utf-8"), encoding="utf-8")
    raw_b = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert isinstance(raw_b, dict)
    pop = raw_b.get("model", {}).get("population", {})
    if isinstance(pop, dict):
        init_f = pop.get("initial_females")
        if isinstance(init_f, list) and init_f:
            init_f[0] = int(init_f[0]) + 1
    cfg_b.write_text(yaml.safe_dump(raw_b, sort_keys=True), encoding="utf-8")

    compare_dir = out_root / "compare"
    cli.main(
        ["compare", str(cfg_a), str(cfg_b), "--out", str(compare_dir), "--no-plots"]
        + (["--overwrite"] if args.overwrite else [])
    )
    cli.main(["report", str(compare_dir)] + (["--overwrite"] if args.overwrite else []))

    compare_pdf = out_root / "compare_report.pdf"
    compare_pdf_cmd = ["pdf", str(compare_dir), "--out", str(compare_pdf)]
    if args.overwrite:
        compare_pdf_cmd.append("--overwrite")
    cli.main(compare_pdf_cmd)

    compare_html = out_root / "compare_report_html"
    if args.overwrite and compare_html.exists():
        cli.main(["html", str(compare_dir), "--out", str(compare_html), "--overwrite"])
    else:
        cli.main(["html", str(compare_dir), "--out", str(compare_html)])

    print(f"[manager_workflow] done: {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
