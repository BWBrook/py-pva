"""Console entrypoint for the optional NiceGUI workbench."""

from __future__ import annotations

import argparse
from pathlib import Path

from .services import WorkbenchError, WorkbenchService


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="pva-workbench")
    parser.add_argument("--study", default="studies/woodhen", help="Locked study bundle path")
    parser.add_argument("--workspace", required=True, help="External mutable workspace path")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--no-open", action="store_true", help="Do not open a browser window")
    args = parser.parse_args(argv)
    try:
        service = WorkbenchService(Path(args.study), Path(args.workspace))
        from nicegui import ui

        from .ui import build_page
    except ImportError as exc:
        raise SystemExit("NiceGUI is optional. Install it with: uv sync --extra workbench") from exc
    except WorkbenchError as exc:
        raise SystemExit(str(exc)) from exc

    @ui.page("/")
    def _page() -> None:
        build_page(service)

    ui.run(
        host="127.0.0.1",
        port=int(args.port),
        show=not bool(args.no_open),
        title="Py-PVA Workbench",
        reload=False,
    )
