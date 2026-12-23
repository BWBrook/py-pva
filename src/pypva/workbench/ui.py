"""NiceGUI adapter for the local Woodhen workbench."""

from __future__ import annotations

import asyncio
from typing import Any

from .services import CompareArtifact, ForkArtifact, WorkbenchError, WorkbenchService


def build_page(service: WorkbenchService) -> None:
    """Build the compact reproduce → fork → compare page."""
    try:
        from nicegui import ui
    except ImportError as exc:  # pragma: no cover - exercised by CLI tests
        raise RuntimeError(
            "Install the optional workbench extra: uv sync --extra workbench"
        ) from exc

    startup_error = ""
    try:
        canonical_done = service.cached_run_valid(service.bundle, "canonical-run", "canonical")
        existing_fork = service.latest_fork()
        fork_done = existing_fork is not None and service.cached_run_valid(
            existing_fork.bundle, "fork-run", "fork-run"
        )
    except WorkbenchError as exc:
        canonical_done = False
        existing_fork = None
        fork_done = False
        startup_error = f"CACHE ERROR: {exc}"
    state: dict[str, Any] = {
        "fork": existing_fork,
        "canonical_done": canonical_done,
        "fork_done": fork_done,
    }
    accent_teal = "#0b6468"
    accent_rust = "#a33124"

    ui.add_head_html(
        """<style>
        :root { --teal:#0b6468; --rust:#a33124; --ink:#202528; --chrome:#f4f6f5; }
        body { background:#f4f6f5; color:var(--ink); font-family:Inter,Arial,sans-serif; }
        .wb-shell { max-width:1460px; margin:0 auto; }
        .wb-main { background:#fff; border:1px solid #d6ddda; border-radius:6px; }
        .wb-rail { background:#f4f6f5; border-right:1px solid #d6ddda; }
        .wb-teal { color:var(--teal); } .wb-rust { color:var(--rust); }
        .wb-caution { color:#7b5300; background:#fff7df; border:1px solid #ddbd64; }
        .wb-table th { background:#f4f6f5; font-weight:600; }
        .wb-main { min-width:0; }
        .wb-table { max-width:100%; overflow-x:auto; }
        @media (max-width:700px) {
            .wb-shell { max-width:100%; }
            .wb-rail { display:none !important; }
            .wb-main { width:100%; min-width:0; border-radius:0; padding:1rem !important; }
            .wb-main .text-2xl { font-size:1.25rem; line-height:1.5rem; }
            .wb-table { display:block; max-width:100%; overflow-x:auto; }
            .q-table__container { max-width:100%; overflow-x:auto; }
        }
        </style>"""
    )

    with ui.column().classes("wb-shell w-full gap-0"):
        with ui.row().classes("w-full items-center px-5 py-3 bg-white border-b"):
            ui.icon("menu", size="22px")
            ui.label("Py-PVA Workbench").classes("text-xl font-semibold")
            ui.space()
            ui.label("LOCKED · PROVISIONAL").classes("text-xs font-bold wb-teal")
            ui.label("LOCAL · 127.0.0.1").classes("text-xs text-gray-500")
        with ui.row().classes("w-full items-stretch gap-0"):
            with ui.column().classes("wb-rail w-64 p-4 gap-3"):
                ui.label("Woodhen reference study").classes("text-lg font-semibold")
                with ui.row().classes("items-center gap-2"):
                    ui.icon("lock").classes("text-gray-700")
                    ui.label("LOCKED").classes("bg-gray-200 px-2 py-1 text-xs font-bold")
                    ui.label("PROVISIONAL").classes(
                        "bg-red-800 text-white px-2 py-1 text-xs font-bold"
                    )
                ui.label(f"Revision {service.canonical_revision[:12]}").classes("text-sm")
                ui.label(
                    "Source commit "
                    f"{service.bundle.revision.metadata.get('source_commit', 'unrecorded')}"
                ).classes("text-xs text-gray-600")
                ui.label("Parent revision — (locked canonical)").classes("text-xs text-gray-600")
                ui.separator()
                ui.label("Calibration / reconstruction").classes("wb-teal font-semibold")
                ui.label("Not independent validation").classes("text-amber-700 text-sm")
                ui.separator()
                for label in [
                    "Study overview",
                    "Parameters",
                    "Scenarios",
                    "Runs",
                    "Results",
                    "Audit log",
                ]:
                    ui.label(label).classes("py-1 text-sm")
            with ui.column().classes("wb-main flex-1 p-6 gap-5"):
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label("Canonical reference translation").classes("text-2xl font-semibold")
                    ui.label("PROVISIONAL · configuration reproduction").classes(
                        "text-amber-800 font-semibold"
                    )
                if startup_error:
                    ui.label(startup_error).classes("text-red-800 font-semibold")
                ui.label(
                    "Calibration / reconstruction is not independent validation. "
                    "All outputs are within-model sensitivity evidence."
                ).classes("wb-caution p-3 rounded")
                with ui.stepper().props("flat alternative-labels").classes("w-full") as steps:
                    with ui.step("Reproduce", icon="play_arrow").props("active-icon=play_arrow"):
                        _reproduce_panel(ui, service, state, accent_teal, steps)
                    with ui.step("Fork", icon="alt_route").props("active-icon=alt_route"):
                        _fork_panel(ui, service, state, accent_rust, steps)
                    with ui.step("Compare", icon="query_stats").props("active-icon=query_stats"):
                        _compare_panel(ui, service, state, accent_teal, accent_rust)


async def _wait_job(
    service: WorkbenchService,
    label: str,
    operation: Any,
    progress: Any,
    message: Any,
) -> object:
    """Run one service operation off the UI loop and surface recoverable state."""
    job = service.jobs.start(label, operation, with_progress=True)
    while True:
        current = service.jobs.get(job.job_id)
        progress.value = current.current / max(current.total, 1)
        if current.status == "completed":
            return current.result
        if current.status == "failed":
            raise WorkbenchError(current.error or "Workbench job failed")
        message.text = f"{label} · {current.phase}"
        await asyncio.sleep(0.1)


def _reproduce_panel(
    ui: Any, service: WorkbenchService, state: dict[str, Any], teal: str, steps: Any
) -> None:
    ui.label("Canonical scenarios").classes("text-lg font-semibold")
    rows = [
        {
            "scenario": "No management",
            "horizon": "40 years",
            "replicates": "1,000",
            "seed": "8727",
            "criterion": "Total = 0",
        },
        {
            "scenario": "Pig control",
            "horizon": "40 years",
            "replicates": "1,000",
            "seed": "8727",
            "criterion": "Total = 0",
        },
        {
            "scenario": "Captive breeding + pig control",
            "horizon": "40 years",
            "replicates": "1,000",
            "seed": "8727",
            "criterion": "Total = 0",
        },
        {
            "scenario": "Rodent eradication",
            "horizon": "5 years",
            "replicates": "1,000",
            "seed": "8727",
            "criterion": "Total = 0",
        },
        {
            "scenario": "Future baseline",
            "horizon": "75 years",
            "replicates": "1,000",
            "seed": "8727",
            "criterion": "Total = 0",
        },
    ]
    ui.table(
        columns=[
            {"name": "scenario", "label": "Scenario", "field": "scenario", "align": "left"},
            {"name": "horizon", "label": "Horizon", "field": "horizon"},
            {"name": "replicates", "label": "Replicates", "field": "replicates"},
            {"name": "seed", "label": "Seed", "field": "seed"},
            {"name": "criterion", "label": "Extinction", "field": "criterion"},
        ],
        rows=rows,
        row_key="scenario",
    ).classes("w-full wb-table")
    progress = ui.linear_progress(value=0).classes("w-full")
    message = ui.label(
        "Canonical receipt found; reproduce again to verify."
        if state["canonical_done"]
        else "Ready to reproduce the locked canonical study."
    ).classes("text-sm")

    async def reproduce() -> None:
        try:
            message.text = "Running five canonical scenarios…"
            progress.value = 0.15
            await _wait_job(
                service,
                "Canonical reproduction",
                lambda callback: service.reproduce(progress=callback),
                progress,
                message,
            )
            progress.value = 1.0
            state["canonical_done"] = True
            message.text = "Canonical reference translation complete."
            steps.next()
        except Exception as exc:
            message.text = f"ERROR: {exc}"
            message.classes("text-red-800")

    ui.button("Reproduce canonical study", icon="play_arrow", on_click=reproduce).props(
        "color=primary"
    ).style(f"background:{teal}")


def _fork_panel(
    ui: Any, service: WorkbenchService, state: dict[str, Any], rust: str, steps: Any
) -> None:
    ui.label("Create exactly one bounded exploratory fork").classes("text-lg font-semibold")
    ui.label("Only one field is editable: configs/01_no_mgmt.yaml → cyclone probability.")
    probability = ui.number("Annual cyclone probability", min=0, max=1, step=0.01, value=0.08)
    ui.label("Exploratory sensitivity assumption · allowed range [0, 1]").classes(
        "text-amber-800 text-sm"
    )
    message = ui.label(
        "Persisted working fork reopened; it retains the exact locked parent revision."
        if isinstance(state.get("fork"), ForkArtifact)
        else "Fork remains WORKING and retains the exact locked parent revision."
    ).classes("text-sm")
    progress = ui.linear_progress(value=0).classes("w-full")

    async def make_fork() -> None:
        if not state["canonical_done"]:
            message.text = "ERROR: reproduce the canonical study first."
            return
        try:
            progress.value = 0.25
            result = await _wait_job(
                service,
                "Fork creation",
                lambda _callback: service.create_fork(float(probability.value)),
                progress,
                message,
            )
            if not isinstance(result, ForkArtifact):
                raise WorkbenchError("Fork job did not return a fork artifact")
            fork = result
            state["fork"] = fork
            progress.value = 1.0
            message.text = (
                f"WORKING fork ready: {fork.bundle.revision_id[:12]} · "
                f"parent {service.canonical_revision[:12]}"
            )
        except Exception as exc:
            message.text = f"ERROR: {exc}"
            message.classes("text-red-800")

    async def run_fork() -> None:
        fork = state.get("fork")
        if not isinstance(fork, ForkArtifact):
            message.text = "ERROR: create the bounded fork first."
            return
        try:
            progress.value = 0.35
            await _wait_job(
                service,
                "Fork run",
                lambda callback: service.run_fork(fork, progress=callback),
                progress,
                message,
            )
            progress.value = 1.0
            state["fork_done"] = True
            message.text = "Exploratory fork run complete."
            steps.next()
        except Exception as exc:
            message.text = f"ERROR: {exc}"
            message.classes("text-red-800")

    with ui.row().classes("gap-3"):
        ui.button("Create exploratory fork", icon="call_split", on_click=make_fork).style(
            f"background:{rust}; color:white"
        )
        ui.button("Run fork", icon="play_arrow", on_click=run_fork).style(
            f"background:{rust}; color:white"
        )


def _compare_panel(
    ui: Any, service: WorkbenchService, state: dict[str, Any], teal: str, rust: str
) -> None:
    ui.label("Within-model sensitivity comparison").classes("text-lg font-semibold")
    message = ui.label(
        "Persisted fork run reopened; compare when ready."
        if state["fork_done"]
        else "Run the exploratory fork to enable comparison."
    ).classes("text-sm")
    output = ui.column().classes("w-full gap-3")

    async def compare() -> None:
        fork = state.get("fork")
        if not state["fork_done"] or not isinstance(fork, ForkArtifact):
            message.text = "ERROR: complete the fork run first."
            return
        try:
            artifact = service.compare(fork)
            message.text = "Matched-design checks passed · within-model sensitivity comparison."
            compare_button.set_visibility(False)
            _render_compare(ui, output, artifact, teal, rust)
        except Exception as exc:
            message.text = f"ERROR: {exc}"
            message.classes("text-red-800")

    compare_button = ui.button("Compare canonical vs fork", icon="compare_arrows", on_click=compare)
    compare_button.style(f"background:{teal}; color:white")


def _render_compare(ui: Any, output: Any, artifact: CompareArtifact, teal: str, rust: str) -> None:
    output.clear()
    diff = artifact.parameter_diff
    ui.label(
        f"{diff['label']}: {diff['canonical']} → {diff['fork']} ({diff['assumption']})"
    ).classes("font-semibold")
    checks = [
        {"check": key.replace("_", " "), "status": "MATCHED" if value else "FAILED"}
        for key, value in artifact.compatibility.items()
    ]
    matched = sum(row["status"] == "MATCHED" for row in checks)
    with ui.expansion(f"Matched-design checks: {matched}/{len(checks)} matched", value=False):
        ui.table(
            columns=[
                {"name": "check", "label": "Matched-design check", "field": "check"},
                {"name": "status", "label": "Status", "field": "status"},
            ],
            rows=checks,
        ).classes("w-full")
    final_rows = []
    for row in artifact.final_risk:
        interval = row["monte_carlo_interval"]
        if not isinstance(interval, list) or len(interval) != 2:
            continue
        final_rows.append(
            {
                "revision": row["revision"],
                "probability": f"{float(str(row['probability'])):.3f}",
                "interval": f"[{float(interval[0]):.3f}, {float(interval[1]):.3f}]",
                "timing": "none"
                if row["median_time_to_quasi_extinction"] is None
                else f"{float(str(row['median_time_to_quasi_extinction'])):.1f}",
            }
        )
    ui.table(
        columns=[
            {"name": "revision", "label": "Revision", "field": "revision"},
            {"name": "probability", "label": "Final-horizon risk", "field": "probability"},
            {
                "name": "interval",
                "label": "95% Wilson Monte Carlo interval",
                "field": "interval",
            },
            {
                "name": "timing",
                "label": "Median simulated time to literal extinction",
                "field": "timing",
            },
        ],
        rows=final_rows,
    ).classes("w-full")
    ui.label(
        artifact.saturation_note
        + " Wilson intervals are marginal finite-replicate Monte Carlo intervals, not uncertainty "
        "for a paired difference, parameters, model structure, or empirical data."
    ).classes("text-sm text-amber-800")
    ui.label("Literal-extinction risk over time").classes("font-semibold")
    generations = [int(str(row["generation"])) for row in artifact.risk_by_generation]
    ui.echart(
        {
            "animation": False,
            "tooltip": {"trigger": "axis"},
            "legend": {"data": ["Canonical reference translation", "Exploratory fork"]},
            "xAxis": {"type": "category", "name": "Year", "data": generations},
            "yAxis": {"type": "value", "name": "Literal-extinction risk", "min": 0, "max": 1},
            "series": [
                {
                    "name": "Canonical reference translation",
                    "type": "line",
                    "data": [float(str(row["canonical"])) for row in artifact.risk_by_generation],
                    "showSymbol": False,
                    "itemStyle": {"color": teal},
                },
                {
                    "name": "Exploratory fork",
                    "type": "line",
                    "data": [float(str(row["fork"])) for row in artifact.risk_by_generation],
                    "showSymbol": False,
                    "itemStyle": {"color": rust},
                },
            ],
        }
    ).classes("w-full h-64")
    ui.label(
        "Population median with simulated-replicate 2.5th\u201397.5th percentile envelope."
    ).classes("text-sm text-gray-600")
    trajectory_series = []
    x_values: list[int] = []
    for revision, color in (("canonical", teal), ("fork", rust)):
        subset = [row for row in artifact.trajectory_intervals if row["revision"] == revision]
        values = sorted(subset, key=lambda row: int(str(row["generation"])))
        x_values = [int(str(row["generation"])) for row in values]
        for statistic, dash in (("median", "solid"), ("q025", "dashed"), ("q975", "dashed")):
            trajectory_series.append(
                {
                    "name": f"{revision} {statistic}",
                    "type": "line",
                    "data": [float(str(row[statistic])) for row in values],
                    "showSymbol": False,
                    "lineStyle": {"type": dash, "opacity": 1 if statistic == "median" else 0.5},
                    "itemStyle": {"color": color},
                }
            )
    ui.echart(
        {
            "animation": False,
            "tooltip": {"trigger": "axis"},
            "legend": {"type": "scroll"},
            "xAxis": {"type": "category", "name": "Year", "data": x_values},
            "yAxis": {"type": "value", "name": "Population", "min": 0},
            "series": trajectory_series,
        }
    ).classes("w-full h-64")
