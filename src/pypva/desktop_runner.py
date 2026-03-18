from __future__ import annotations

import os
import platform
import subprocess
import webbrowser
from dataclasses import dataclass
from pathlib import Path

from .api import load_config, run, write_outputs
from .progress import ProgressCallback
from .report_pack import ReportPackError, build_html_report


@dataclass(frozen=True, slots=True)
class DesktopRunOptions:
    """Options for the desktop wrapper run (GUI or scripted)."""

    config_path: Path
    out_dir: Path
    overwrite: bool = False
    workers: int = 1
    seed: int | None = None
    make_plots: bool = True
    build_html: bool = True


@dataclass(frozen=True, slots=True)
class DesktopRunResult:
    run_dir: Path
    html_dir: Path | None = None


def run_desktop_job(
    opts: DesktopRunOptions, *, progress: ProgressCallback | None = None
) -> DesktopRunResult:
    cfg = load_config(opts.config_path)
    result = run(cfg, seed=opts.seed, workers=int(opts.workers), progress=progress)
    run_dir = write_outputs(
        cfg,
        result,
        opts.out_dir,
        overwrite=opts.overwrite,
        make_plots=opts.make_plots,
    )

    html_dir: Path | None = None
    if opts.build_html:
        html_dir = run_dir / "report_html"
        try:
            build_html_report(run_dir, html_dir, overwrite=True, no_plots=not opts.make_plots)
        except (OSError, ValueError, ReportPackError) as exc:
            raise ValueError(f"Failed to build HTML report: {exc}") from None

    return DesktopRunResult(run_dir=run_dir, html_dir=html_dir)


def open_in_file_manager(path: Path) -> None:
    path = Path(path).resolve()
    system = platform.system()
    if system == "Windows":
        os.startfile(str(path))  # type: ignore[attr-defined]
        return

    if system == "Darwin":
        subprocess.run(["open", str(path)], check=False)
        return

    subprocess.run(["xdg-open", str(path)], check=False)


def open_html_report(html_dir: Path) -> None:
    index = Path(html_dir) / "index.html"
    if index.exists():
        webbrowser.open(index.as_uri())
    else:
        open_in_file_manager(Path(html_dir))


def default_out_dir_for_config(config_path: Path, *, base_dir: Path) -> Path:
    stem = config_path.stem
    safe = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in stem)
    return Path(base_dir) / safe
