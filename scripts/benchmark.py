#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pypva


@dataclass(frozen=True, slots=True)
class Timing:
    workers: int
    seconds: float


def _write_json(path: Path, payload: object) -> None:
    text = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")


def _mean(xs: list[float]) -> float:
    if not xs:
        return float("nan")
    return float(sum(xs) / float(len(xs)))


def _sd(xs: list[float]) -> float:
    if len(xs) <= 1:
        return float("nan")
    mu = _mean(xs)
    var = sum((x - mu) ** 2 for x in xs) / float(len(xs))
    return float(var**0.5)


def _profile_one_run(
    cfg_path: Path,
    *,
    workers: int,
    out_dir: Path,
    seed_override: int | None,
) -> None:
    import cProfile
    import pstats

    out_dir.mkdir(parents=True, exist_ok=True)
    prof_path = out_dir / f"profile_workers_{workers}.pstats"
    txt_path = out_dir / f"profile_workers_{workers}.txt"

    cfg = pypva.load_config(cfg_path)

    def _run() -> None:
        _ = pypva.run(cfg, seed=seed_override, workers=workers)

    profiler = cProfile.Profile()
    profiler.runcall(_run)
    profiler.dump_stats(str(prof_path))

    stats = pstats.Stats(profiler)
    stats.sort_stats("cumulative")
    with txt_path.open("w", encoding="utf-8") as fh:
        fh.write(f"py-pva {pypva.__version__}\n")
        fh.write(f"workers={workers}\n")
        if seed_override is not None:
            fh.write(f"seed_override={seed_override}\n")
        fh.write("\nTop 50 (cumulative):\n")
        stats.stream = fh
        stats.print_stats(50)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="benchmark.py",
        description="Minimal benchmark/profiling harness for py-pva (offline; deterministic).",
    )
    parser.add_argument(
        "--config",
        default="example_params.yaml",
        help="Path to a run config YAML (default: example_params.yaml).",
    )
    parser.add_argument(
        "--out",
        default="artefacts/benchmarks",
        help="Output directory for benchmark JSON and optional profiles.",
    )
    parser.add_argument(
        "--workers",
        nargs="+",
        type=int,
        default=[1, 2, 4],
        help="One or more worker counts to benchmark (default: 1 2 4).",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=3,
        help="Timed repeats per worker count (default: 3).",
    )
    parser.add_argument(
        "--warmup",
        type=int,
        default=1,
        help="Warmup runs per worker count (not timed) (default: 1).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional base seed override for the benchmark runs.",
    )
    parser.add_argument(
        "--profile",
        action="store_true",
        help="Also write cProfile outputs for the first worker count.",
    )

    args = parser.parse_args(argv)
    cfg_path = Path(args.config).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    workers_list = [int(w) for w in args.workers]
    if any(w < 1 for w in workers_list):
        raise SystemExit("--workers values must be >= 1")
    repeats = int(args.repeats)
    warmup = int(args.warmup)
    if repeats < 1:
        raise SystemExit("--repeats must be >= 1")
    if warmup < 0:
        raise SystemExit("--warmup must be >= 0")

    cfg = pypva.load_config(cfg_path)

    timings: list[Timing] = []
    for w in workers_list:
        for _ in range(warmup):
            _ = pypva.run(cfg, seed=args.seed, workers=w)

        for _ in range(repeats):
            t0 = time.perf_counter()
            result = pypva.run(cfg, seed=args.seed, workers=w)
            # Read one metric so the work is not optimized away (and to sanity-check outputs).
            _ = float(result.summary.get("quasi_extinction_probability", float("nan")))
            dt = time.perf_counter() - t0
            timings.append(Timing(workers=w, seconds=float(dt)))

    rows: list[dict[str, Any]] = []
    for w in workers_list:
        xs = [t.seconds for t in timings if t.workers == w]
        rows.append(
            {
                "workers": int(w),
                "repeats": int(repeats),
                "seconds": xs,
                "mean_seconds": _mean(xs),
                "sd_seconds": _sd(xs),
                "min_seconds": float(min(xs)) if xs else float("nan"),
                "max_seconds": float(max(xs)) if xs else float("nan"),
            }
        )

    base_mean = next((r["mean_seconds"] for r in rows if int(r["workers"]) == 1), None)
    for r in rows:
        if base_mean is None or not isinstance(base_mean, (int, float)) or base_mean <= 0:
            r["speedup_vs_workers_1"] = float("nan")
        else:
            r["speedup_vs_workers_1"] = float(base_mean) / float(r["mean_seconds"])

    payload: dict[str, Any] = {
        "package_version": pypva.__version__,
        "config_file": cfg_path.name,
        "config_hash": cfg.config_hash(),
        "seed_override": args.seed,
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "results": rows,
    }

    out_json = out_dir / "benchmark.json"
    _write_json(out_json, payload)
    print(str(out_json))

    if bool(args.profile):
        first_workers = workers_list[0]
        _profile_one_run(cfg_path, workers=first_workers, out_dir=out_dir, seed_override=args.seed)
        print(str(out_dir / f"profile_workers_{first_workers}.txt"))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
