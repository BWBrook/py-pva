from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import yaml

from pypva import cli


def _copy_config(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _write_yaml(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, sort_keys=True), encoding="utf-8")


def _load_yaml(path: Path) -> dict:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise SystemExit(f"Expected a mapping in YAML file: {path}")
    return raw


def _make_compare_configs(*, base_cfg: Path, out_root: Path) -> tuple[Path, Path]:
    a = out_root / "inputs" / "compare_a.yaml"
    b = out_root / "inputs" / "compare_b.yaml"

    raw = _load_yaml(base_cfg)

    # Scenario A: baseline (identical to base)
    _write_yaml(a, raw)

    # Scenario B: a small intervention-ish change to make comparison plots non-degenerate.
    raw_b = _load_yaml(base_cfg)
    model = raw_b.get("model", {})
    if isinstance(model, dict):
        pop = model.get("population", {})
        if isinstance(pop, dict):
            k = pop.get("carrying_capacity")
            if isinstance(k, (int, float)):
                pop["carrying_capacity"] = int(k) + 50
            else:
                pop["carrying_capacity"] = 550
    _write_yaml(b, raw_b)

    return a, b


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Generate the canonical acceptance artefacts for a release candidate or release. "
            "This is meant to be run on a single machine (numeric outputs deterministic; "
            "plots are derived and not guaranteed byte-identical cross-platform)."
        )
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("artefacts/rc1_acceptance"),
        help="Output folder for the acceptance artefacts.",
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="Overwrite existing output folders."
    )
    args = parser.parse_args(argv)

    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    # --- Inputs (copied for bundle portability) ---
    base_config_src = Path("example_params.yaml")
    if not base_config_src.exists():
        raise SystemExit(f"Missing config: {base_config_src}")
    base_config = out_root / "inputs" / "example_params.yaml"
    _copy_config(base_config_src, base_config)

    gsa_spec_src = Path("examples/specs/gsa_spec_toy.yaml")
    if not gsa_spec_src.exists():
        raise SystemExit(f"Missing GSA spec: {gsa_spec_src}")
    gsa_spec = out_root / "inputs" / "gsa_spec_toy.yaml"
    _copy_config(gsa_spec_src, gsa_spec)

    metapop_src = Path("examples/metapop_params.yaml")
    if not metapop_src.exists():
        raise SystemExit(f"Missing metapop config: {metapop_src}")
    metapop_cfg = out_root / "inputs" / "metapop_params.yaml"
    _copy_config(metapop_src, metapop_cfg)

    # --- Run ---
    run_dir = out_root / "run"
    run_cmd = ["run", str(base_config), "--out", str(run_dir)]
    if args.overwrite:
        run_cmd.append("--overwrite")
    cli.main(run_cmd)

    # --- Compare ---
    cfg_a, cfg_b = _make_compare_configs(base_cfg=base_config, out_root=out_root)
    compare_dir = out_root / "compare"
    compare_cmd = [
        "compare",
        str(cfg_a),
        str(cfg_b),
        "--out",
        str(compare_dir),
        "--names",
        "baseline",
        "higher_K",
    ]
    if args.overwrite:
        compare_cmd.append("--overwrite")
    cli.main(compare_cmd)

    # --- Sweep ---
    sweep_dir = out_root / "sweep"
    sweep_cmd = [
        "sweep",
        str(base_config),
        "--out",
        str(sweep_dir),
        "--param",
        "model.population.carrying_capacity",
        "--values",
        "200",
        "300",
        "400",
        "500",
        "--seed",
        "12345",
    ]
    if args.overwrite:
        sweep_cmd.append("--overwrite")
    cli.main(sweep_cmd)

    # --- GSA ---
    gsa_dir = out_root / "gsa"
    gsa_cmd = [
        "gsa",
        str(base_config),
        "--spec",
        str(gsa_spec),
        "--out",
        str(gsa_dir),
        "--seed",
        "12345",
    ]
    if args.overwrite:
        gsa_cmd.append("--overwrite")
    cli.main(gsa_cmd)

    # --- (Optional) Metapopulation run ---
    # We include this because many “1.0” users will use single-pop only,
    # but metapop is a flagship capability.
    metapop_dir = out_root / "metapop_run"
    meta_cmd = ["run", str(metapop_cfg), "--out", str(metapop_dir)]
    if args.overwrite:
        meta_cmd.append("--overwrite")
    cli.main(meta_cmd)

    print(f"[rc_acceptance] done: {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
