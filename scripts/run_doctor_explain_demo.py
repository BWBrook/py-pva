from __future__ import annotations

import argparse
import contextlib
import io
from pathlib import Path

from pypva import cli


def _ensure_empty_dir(path: Path, *, overwrite: bool) -> None:
    if path.exists() and any(path.iterdir()) and not overwrite:
        raise SystemExit(f"Output directory is not empty (use --overwrite): {path}")
    path.mkdir(parents=True, exist_ok=True)


def _run_cli_to_text(argv: list[str]) -> tuple[str, str]:
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        cli.main(argv)
    return stdout.getvalue(), stderr.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate small text artefacts demonstrating `pva doctor` and `pva explain`."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("artefacts/doctor_explain"),
        help="Output directory for text artefacts.",
    )
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing outputs.")
    args = parser.parse_args(argv)

    out_dir: Path = args.out
    _ensure_empty_dir(out_dir, overwrite=bool(args.overwrite))

    # Prefer the final 1.0 acceptance bundle when present, but fall back to rc1 for
    # backwards compatibility with older bundles.
    base = Path("artefacts/1.0.0_acceptance")
    if not base.exists():
        base = Path("artefacts/rc1_acceptance")

    example_cfg = base / "inputs" / "example_params.yaml"
    example_run = base / "run"
    if not example_cfg.exists() or not example_run.exists():
        raise SystemExit(
            "Expected RC acceptance artefacts are missing. Run:\n"
            "  uv run python scripts/run_rc_acceptance.py --out "
            "artefacts/1.0.0_acceptance --overwrite\n"
            "before generating the doctor/explain demo."
        )

    out, err = _run_cli_to_text(
        [
            "doctor",
            "--config",
            str(example_cfg),
            "--output-dir",
            str(example_run),
        ]
    )
    (out_dir / "doctor.txt").write_text(out, encoding="utf-8")
    (out_dir / "doctor.stderr.txt").write_text(err, encoding="utf-8")

    out, err = _run_cli_to_text(["explain", str(example_cfg)])
    (out_dir / "explain_example_params.txt").write_text(out, encoding="utf-8")
    (out_dir / "explain_example_params.stderr.txt").write_text(err, encoding="utf-8")

    actions_cfg = Path("examples/teaching/lab04_harvest.yaml")
    out, err = _run_cli_to_text(["explain", str(actions_cfg)])
    (out_dir / "explain_actions_harvest.txt").write_text(out, encoding="utf-8")
    (out_dir / "explain_actions_harvest.stderr.txt").write_text(err, encoding="utf-8")

    print(f"[doctor_explain_demo] wrote: {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
