from __future__ import annotations

import dataclasses
import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from ._version import __version__
from .api import run as run_pva
from .api import write_outputs as write_run_outputs
from .config import ConfigError, PVAConfig, load_config
from .output_contract import CURRENT_OUTPUT_SCHEMA_VERSION, required_run_files
from .progress import ProgressCallback, ProgressEvent
from .project_output_contract import (
    CURRENT_PROJECT_OUTPUT_SCHEMA_VERSION,
    MIN_SUPPORTED_PROJECT_OUTPUT_SCHEMA_VERSION,
    required_project_root_files,
)
from .quasi_extinction import quasi_extinction_from_summary
from .report_pack import ReportPackError, build_html_report, build_pdf_report


class ProjectError(ValueError):
    """Base class for project-related errors."""


class ProjectConfigError(ProjectError):
    """Raised when a project file is invalid (schema/validation)."""


class ProjectRunError(ProjectError):
    """Raised when a project run fails (IO/simulation/export/reporting)."""


CURRENT_PROJECT_SCHEMA_VERSION = 1
MIN_SUPPORTED_PROJECT_SCHEMA_VERSION = 1


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ProjectConfigError(message)


def _require_keys(dct: dict[str, Any], allowed: set[str], context: str) -> None:
    unknown = set(dct) - allowed
    if unknown:
        unknown_str = ", ".join(sorted(unknown))
        allowed_str = ", ".join(sorted(allowed))
        raise ProjectConfigError(
            f"{context}: unknown keys: {unknown_str}. Allowed keys: {allowed_str}"
        )


@dataclass(frozen=True, slots=True)
class ProjectScenario:
    id: str
    config: str
    seed: int | None = None

    def validate(self) -> None:
        _require(self.id.strip() != "", "scenarios[].id must be non-empty")
        _require(self.config.strip() != "", f"scenario {self.id!r}: config must be non-empty")


@dataclass(frozen=True, slots=True)
class ProjectCompare:
    enabled: bool = True
    scenarios: list[str] | None = None
    seed: int | None = None
    independent_seeds: bool = False

    def validate(self, *, known_scenarios: set[str]) -> None:
        if self.scenarios is None:
            return
        _require(len(self.scenarios) > 0, "compare.scenarios must be a non-empty list when set")
        for s in self.scenarios:
            _require(s in known_scenarios, f"compare.scenarios: unknown scenario id: {s!r}")


@dataclass(frozen=True, slots=True)
class ProjectSweep:
    id: str
    base_scenario: str
    param: str
    values: list[object]
    seed: int | None = None
    independent_seeds: bool = False

    def validate(self, *, known_scenarios: set[str]) -> None:
        _require(self.id.strip() != "", "sweeps[].id must be non-empty")
        _require(
            self.base_scenario in known_scenarios,
            f"sweeps[{self.id!r}]: base_scenario must reference an existing scenario id",
        )
        _require(self.param.strip() != "", f"sweeps[{self.id!r}]: param must be non-empty")
        _require(len(self.values) > 0, f"sweeps[{self.id!r}]: values must be non-empty")


@dataclass(frozen=True, slots=True)
class ProjectGSA:
    id: str
    base_scenario: str
    spec: str
    seed: int | None = None
    independent_seeds: bool = False

    def validate(self, *, known_scenarios: set[str]) -> None:
        _require(self.id.strip() != "", "gsa[].id must be non-empty")
        _require(
            self.base_scenario in known_scenarios,
            f"gsa[{self.id!r}]: base_scenario must reference an existing scenario id",
        )
        _require(self.spec.strip() != "", f"gsa[{self.id!r}]: spec must be non-empty")


@dataclass(frozen=True, slots=True)
class ProjectExecution:
    workers: int = 1

    def validate(self) -> None:
        _require(int(self.workers) >= 1, "execution.workers must be >= 1")


@dataclass(frozen=True, slots=True)
class ProjectReporting:
    build_html: bool = True
    build_pdf: bool = False
    no_plots: bool = False


@dataclass(frozen=True, slots=True)
class PVAProject:
    """GUI-friendly multi-scenario study definition (project file)."""

    project_schema_version: int
    name: str
    description: str | None
    scenarios: list[ProjectScenario]
    compare: ProjectCompare
    sweeps: list[ProjectSweep]
    gsa: list[ProjectGSA]
    execution: ProjectExecution
    reporting: ProjectReporting
    base_dir: Path

    def validate(self) -> None:
        _require(self.name.strip() != "", "name must be non-empty")
        _require(len(self.scenarios) > 0, "scenarios must be non-empty")

        ids = [s.id for s in self.scenarios]
        _require(len(set(ids)) == len(ids), "scenario ids must be unique")
        known = set(ids)

        for s in self.scenarios:
            s.validate()
            cfg_path = self.resolve_path(s.config)
            _require(cfg_path.exists(), f"scenario {s.id!r}: config path not found: {cfg_path}")
            try:
                load_config(cfg_path)
            except ConfigError as exc:
                raise ProjectConfigError(f"scenario {s.id!r}: invalid config: {exc}") from exc

        self.compare.validate(known_scenarios=known)
        for sw in self.sweeps:
            sw.validate(known_scenarios=known)
        for g in self.gsa:
            g.validate(known_scenarios=known)
            spec_path = self.resolve_path(g.spec)
            _require(spec_path.exists(), f"gsa {g.id!r}: spec path not found: {spec_path}")

        self.execution.validate()

    def resolve_path(self, raw: str) -> Path:
        return (self.base_dir / raw).resolve()

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_schema_version": int(self.project_schema_version),
            "name": self.name,
            "description": self.description,
            "scenarios": [{"id": s.id, "config": s.config, "seed": s.seed} for s in self.scenarios],
            "compare": dataclasses.asdict(self.compare),
            "sweeps": [dataclasses.asdict(sw) for sw in self.sweeps],
            "gsa": [dataclasses.asdict(g) for g in self.gsa],
            "execution": dataclasses.asdict(self.execution),
            "reporting": dataclasses.asdict(self.reporting),
        }

    def normalized_yaml(self) -> str:
        return yaml.safe_dump(self.to_dict(), sort_keys=True)


def _parse_project_v1(raw: dict[str, Any], *, base_dir: Path) -> PVAProject:
    allowed = {
        "project_schema_version",
        "name",
        "description",
        "scenarios",
        "compare",
        "sweeps",
        "gsa",
        "execution",
        "reporting",
    }
    _require_keys(raw, allowed, context="project")

    scenarios_raw = raw.get("scenarios", [])
    _require(isinstance(scenarios_raw, list), "scenarios must be a list")
    scenarios: list[ProjectScenario] = []
    for i, s in enumerate(scenarios_raw):
        _require(isinstance(s, dict), f"scenarios[{i}] must be a mapping")
        _require_keys(s, {"id", "config", "seed"}, context=f"scenarios[{i}]")
        scenarios.append(
            ProjectScenario(
                id=str(s.get("id", "")),
                config=str(s.get("config", "")),
                seed=int(s["seed"]) if s.get("seed", None) is not None else None,
            )
        )

    compare_raw = raw.get("compare", {})
    _require(isinstance(compare_raw, dict), "compare must be a mapping")
    _require_keys(
        compare_raw, {"enabled", "scenarios", "seed", "independent_seeds"}, context="compare"
    )
    compare = ProjectCompare(
        enabled=bool(compare_raw.get("enabled", True)),
        scenarios=(
            [str(x) for x in compare_raw["scenarios"]]
            if compare_raw.get("scenarios", None) is not None
            else None
        ),
        seed=int(compare_raw["seed"]) if compare_raw.get("seed", None) is not None else None,
        independent_seeds=bool(compare_raw.get("independent_seeds", False)),
    )

    sweeps_raw = raw.get("sweeps", [])
    _require(isinstance(sweeps_raw, list), "sweeps must be a list")
    sweeps: list[ProjectSweep] = []
    for i, sw in enumerate(sweeps_raw):
        _require(isinstance(sw, dict), f"sweeps[{i}] must be a mapping")
        _require_keys(
            sw,
            {"id", "base_scenario", "param", "values", "seed", "independent_seeds"},
            context=f"sweeps[{i}]",
        )
        values = sw.get("values", [])
        _require(isinstance(values, list), f"sweeps[{i}].values must be a list")
        sweeps.append(
            ProjectSweep(
                id=str(sw.get("id", "")),
                base_scenario=str(sw.get("base_scenario", "")),
                param=str(sw.get("param", "")),
                values=list(values),
                seed=int(sw["seed"]) if sw.get("seed", None) is not None else None,
                independent_seeds=bool(sw.get("independent_seeds", False)),
            )
        )

    gsa_raw = raw.get("gsa", [])
    _require(isinstance(gsa_raw, list), "gsa must be a list")
    gsa: list[ProjectGSA] = []
    for i, g in enumerate(gsa_raw):
        _require(isinstance(g, dict), f"gsa[{i}] must be a mapping")
        _require_keys(
            g, {"id", "base_scenario", "spec", "seed", "independent_seeds"}, context=f"gsa[{i}]"
        )
        gsa.append(
            ProjectGSA(
                id=str(g.get("id", "")),
                base_scenario=str(g.get("base_scenario", "")),
                spec=str(g.get("spec", "")),
                seed=int(g["seed"]) if g.get("seed", None) is not None else None,
                independent_seeds=bool(g.get("independent_seeds", False)),
            )
        )

    exec_raw = raw.get("execution", {})
    _require(isinstance(exec_raw, dict), "execution must be a mapping")
    _require_keys(exec_raw, {"workers"}, context="execution")
    execution = ProjectExecution(workers=int(exec_raw.get("workers", 1)))

    rep_raw = raw.get("reporting", {})
    _require(isinstance(rep_raw, dict), "reporting must be a mapping")
    _require_keys(rep_raw, {"build_html", "build_pdf", "no_plots"}, context="reporting")
    reporting = ProjectReporting(
        build_html=bool(rep_raw.get("build_html", True)),
        build_pdf=bool(rep_raw.get("build_pdf", False)),
        no_plots=bool(rep_raw.get("no_plots", False)),
    )

    return PVAProject(
        project_schema_version=int(
            raw.get("project_schema_version", CURRENT_PROJECT_SCHEMA_VERSION)
        ),
        name=str(raw.get("name", "")),
        description=(str(raw["description"]) if raw.get("description") is not None else None),
        scenarios=scenarios,
        compare=compare,
        sweeps=sweeps,
        gsa=gsa,
        execution=execution,
        reporting=reporting,
        base_dir=base_dir,
    )


def load_project(path: str | Path) -> PVAProject:
    path = Path(path).resolve()
    base_dir = path.parent
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ProjectConfigError(f"Could not read project file: {path}") from exc
    _require(isinstance(raw, dict), "Project file must be a YAML mapping at the top level")

    # v0 legacy: missing explicit version; treated as v1 with the same keys.
    v_raw = raw.get("project_schema_version", 0)
    try:
        v = int(v_raw)
    except (TypeError, ValueError) as exc:
        raise ProjectConfigError("project_schema_version must be an integer") from exc

    if v == 0:
        raw = dict(raw)
        raw["project_schema_version"] = CURRENT_PROJECT_SCHEMA_VERSION
        v = CURRENT_PROJECT_SCHEMA_VERSION

    _require(
        MIN_SUPPORTED_PROJECT_SCHEMA_VERSION <= v <= CURRENT_PROJECT_SCHEMA_VERSION,
        f"Unsupported project schema version {v} "
        f"(supported {MIN_SUPPORTED_PROJECT_SCHEMA_VERSION}..{CURRENT_PROJECT_SCHEMA_VERSION})",
    )

    proj = _parse_project_v1(raw, base_dir=base_dir)
    proj.validate()
    return proj


def write_project(project: PVAProject, out_path: str | Path, *, overwrite: bool) -> Path:
    out_path = Path(out_path).resolve()
    if out_path.exists() and not overwrite:
        raise ProjectRunError(f"Refusing to overwrite existing file (use --force): {out_path}")
    try:
        out_path.write_text(project.normalized_yaml(), encoding="utf-8")
    except OSError as exc:
        raise ProjectRunError(str(exc)) from None
    return out_path


def write_project_outputs_metadata(out_dir: Path, *, project: PVAProject) -> None:
    write_project_outputs_metadata_full(out_dir, project=project, scenario_runs=[])


def write_project_outputs_metadata_full(
    out_dir: Path,
    *,
    project: PVAProject,
    scenario_runs: list[dict[str, object]],
    seed_override: int | None = None,
    workers_override: int | None = None,
) -> None:
    payload: dict[str, object] = {
        "package_version": __version__,
        "project_schema_version": int(project.project_schema_version),
        "project_output_schema_version": int(CURRENT_PROJECT_OUTPUT_SCHEMA_VERSION),
        "output_schema_version": int(CURRENT_OUTPUT_SCHEMA_VERSION),
        "scenario_runs": scenario_runs,
    }
    if seed_override is not None:
        payload["seed_override"] = int(seed_override)
    if workers_override is not None:
        payload["workers_override"] = int(workers_override)
    (out_dir / "project_metadata.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _read_run_metadata(run_dir: Path) -> dict[str, object] | None:
    path = run_dir / "run_metadata.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _read_project_metadata(out_dir: Path) -> dict[str, object] | None:
    path = out_dir / "project_metadata.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _maybe_int(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _project_output_schema_version(meta: dict[str, object]) -> int:
    raw = meta.get("project_output_schema_version", 0)
    return _maybe_int(raw) or 0


def validate_project_outputs_dir(out_dir: Path) -> None:
    """Validate that `out_dir` is a supported project outputs folder."""
    meta = _read_project_metadata(out_dir)
    if meta is None:
        raise ProjectRunError(
            f"Not a project outputs folder (missing project_metadata.json): {out_dir}"
        )

    v = _project_output_schema_version(meta)
    if not (
        MIN_SUPPORTED_PROJECT_OUTPUT_SCHEMA_VERSION <= v <= CURRENT_PROJECT_OUTPUT_SCHEMA_VERSION
    ):
        raise ProjectRunError(
            f"Unsupported project output schema version {v} "
            f"(supported {MIN_SUPPORTED_PROJECT_OUTPUT_SCHEMA_VERSION}.."
            f"{CURRENT_PROJECT_OUTPUT_SCHEMA_VERSION})"
        )

    for name in required_project_root_files(v):
        if not (out_dir / name).exists():
            raise ProjectRunError(f"Invalid project outputs folder (missing {name}): {out_dir}")


def _resolved_config_for_run(cfg: PVAConfig, *, seed_override: int | None) -> PVAConfig:
    """Mirror `pypva.api.run` resolution without running the simulation."""
    resolved = cfg.resolved_seed()
    if seed_override is not None:
        resolved = dataclasses.replace(
            resolved,
            simulation=dataclasses.replace(resolved.simulation, seed=int(seed_override)),
        )
    resolved.validate()
    return resolved


def _run_dir_matches_expected_config(run_dir: Path, *, expected_hash: str) -> bool:
    meta = _read_run_metadata(run_dir)
    if meta is None:
        return False
    if str(meta.get("config_hash", "")) != str(expected_hash):
        return False
    out_v = _maybe_int(meta.get("output_schema_version", 0)) or 0
    return all((run_dir / name).exists() for name in required_run_files(out_v))


def template_project_yaml() -> str:
    """Template project file (schema v1)."""
    payload: dict[str, Any] = {
        "project_schema_version": CURRENT_PROJECT_SCHEMA_VERSION,
        "name": "Example py-pva project",
        "description": "Multi-scenario study driven by a single YAML project file.",
        "scenarios": [
            {"id": "baseline", "config": "example_params.yaml", "seed": None},
            {"id": "actions_single", "config": "examples/actions_single.yaml", "seed": None},
        ],
        "compare": {"enabled": True, "scenarios": None, "seed": None, "independent_seeds": False},
        "sweeps": [
            {
                "id": "carry_capacity_sweep",
                "base_scenario": "baseline",
                "param": "model.population.carrying_capacity",
                "values": [100, 200, 300, 400, 500],
                "seed": None,
                "independent_seeds": False,
            }
        ],
        "gsa": [
            {
                "id": "toy_gsa",
                "base_scenario": "baseline",
                "spec": "examples/specs/gsa_spec_toy.yaml",
                "seed": None,
                "independent_seeds": False,
            }
        ],
        "execution": {"workers": 1},
        "reporting": {"build_html": True, "build_pdf": False, "no_plots": False},
    }
    return yaml.safe_dump(payload, sort_keys=True)


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _ensure_output_dir(out_dir: Path, *, overwrite: bool) -> None:
    out_dir = out_dir.resolve()
    if out_dir.exists():
        if not out_dir.is_dir():
            raise ProjectRunError(f"Output path exists and is not a directory: {out_dir}")
        if not overwrite and any(out_dir.iterdir()):
            raise ProjectRunError(f"Output directory is not empty (use --overwrite): {out_dir}")
    else:
        out_dir.mkdir(parents=True, exist_ok=True)


def _time_step_xlabel(units: list[str]) -> str:
    cleaned = {str(u).strip() or "time steps" for u in units}
    if len(cleaned) == 1:
        unit = next(iter(cleaned))
        return "Year" if unit.lower() in {"year", "years"} else f"Time step ({unit})"
    return "Time step"


def run_project(
    project: PVAProject,
    out_dir: str | Path,
    *,
    overwrite: bool,
    seed: int | None,
    workers: int | None,
    progress: ProgressCallback | None = None,
) -> Path:
    """Run a multi-scenario project end-to-end and write a structured output folder."""

    out_dir = Path(out_dir).resolve()
    _ensure_output_dir(out_dir, overwrite=overwrite)

    def _emit(ev: ProgressEvent) -> None:
        if progress is None:
            return
        try:
            progress(ev)
        except Exception:
            return

    # Write metadata + a normalized project snapshot for auditability.
    (out_dir / "project.normalized.yaml").write_text(project.normalized_yaml(), encoding="utf-8")
    write_project_outputs_metadata_full(
        out_dir,
        project=project,
        scenario_runs=[],
        seed_override=seed,
        workers_override=workers,
    )

    scenarios_dir = out_dir / "scenarios"
    scenarios_dir.mkdir(parents=True, exist_ok=True)

    scenario_out_dirs: dict[str, Path] = {}
    scenario_rows: list[dict[str, object]] = []

    # --- Run scenarios (with caching/resume) ---
    _emit(
        ProgressEvent(
            kind="project_start",
            total=len(project.scenarios),
            message="Project started",
        )
    )
    for idx, s in enumerate(project.scenarios, start=1):
        _emit(
            ProgressEvent(
                kind="project_scenario_start",
                scenario=s.id,
                current=idx,
                total=len(project.scenarios),
                message=f"Scenario {s.id} started",
            )
        )
        cfg_path = project.resolve_path(s.config)
        cfg = load_config(cfg_path)

        effective_workers = int(workers) if workers is not None else int(project.execution.workers)
        run_out = scenarios_dir / s.id

        requested_seed: int | None
        if seed is not None:
            requested_seed = int(seed)
        elif s.seed is not None:
            requested_seed = int(s.seed)
        else:
            requested_seed = None

        # Resume semantics: when no explicit seed is requested, treat an existing run folder as
        # canonical and reuse its base seed so re-running a project into the same output dir is
        # deterministic by default.
        resume_seed = requested_seed
        if resume_seed is None and run_out.exists():
            prev_meta = _read_run_metadata(run_out)
            if prev_meta is not None:
                seed_val = _maybe_int(prev_meta.get("base_seed", None))
                if seed_val is not None:
                    resume_seed = seed_val

        expected_cfg = _resolved_config_for_run(cfg, seed_override=resume_seed)
        expected_hash = expected_cfg.config_hash()

        reused = False
        if run_out.exists() and _run_dir_matches_expected_config(
            run_out, expected_hash=expected_hash
        ):
            reused = True
        else:
            # Clear mismatched/partial folders so the output dir is never a mix of multiple runs.
            if run_out.exists():
                shutil.rmtree(run_out)
                # Best-effort guardrail to make "reused vs rerun" distinguishable in tests/logs.
                time.sleep(0.001)

            def _scenario_progress(ev: ProgressEvent, scenario: str = s.id) -> None:
                _emit(
                    ProgressEvent(
                        kind=ev.kind,
                        message=ev.message,
                        current=ev.current,
                        total=ev.total,
                        replicate=ev.replicate,
                        scenario=scenario,
                    )
                )

            result = run_pva(
                cfg, seed=resume_seed, workers=effective_workers, progress=_scenario_progress
            )
            run_out = write_run_outputs(
                cfg,
                result,
                run_out,
                overwrite=True,
                make_plots=not bool(project.reporting.no_plots),
            )
        scenario_out_dirs[s.id] = run_out

        summary = json.loads((run_out / "summary.json").read_text(encoding="utf-8"))
        meta = json.loads((run_out / "run_metadata.json").read_text(encoding="utf-8"))
        qx = quasi_extinction_from_summary(summary)
        scenario_rows.append(
            {
                "scenario": s.id,
                "config_file": s.config,
                "scenario_dir": str(Path("scenarios") / s.id),
                "config_hash": str(meta.get("config_hash", "")),
                "base_seed": int(meta.get("base_seed", 0)),
                "replicates": int(summary.get("replicates", 0)),
                "quasi_extinction_criterion": str(qx.criterion),
                "quasi_extinction_total_threshold": qx.total,
                "quasi_extinction_female_threshold": qx.female,
                "quasi_extinction_male_threshold": qx.male,
                "quasi_extinction_probability": float(
                    summary.get("quasi_extinction_probability", float("nan"))
                ),
                "median_time_to_quasi_extinction": float(
                    summary.get("median_time_to_quasi_extinction", float("nan"))
                ),
                "mean_time_to_quasi_extinction": float(
                    summary.get("mean_time_to_quasi_extinction", float("nan"))
                ),
                "reused": bool(reused),
            }
        )
        _emit(
            ProgressEvent(
                kind="project_scenario_done",
                scenario=s.id,
                current=idx,
                total=len(project.scenarios),
                message=f"Scenario {s.id} {'reused' if reused else 'complete'}",
            )
        )

        # Optional per-scenario manager report packs (run outputs only).
        if project.reporting.build_html:
            try:
                build_html_report(
                    run_out,
                    run_out / "report_html",
                    overwrite=True,
                    no_plots=bool(project.reporting.no_plots),
                )
            except (OSError, ValueError, ReportPackError) as exc:
                raise ProjectRunError(
                    f"Scenario {s.id!r}: failed to build HTML report: {exc}"
                ) from None

        if project.reporting.build_pdf:
            try:
                build_pdf_report(
                    run_out,
                    run_out / "report.pdf",
                    overwrite=True,
                    no_plots=bool(project.reporting.no_plots),
                )
            except (OSError, ValueError, ReportPackError) as exc:
                raise ProjectRunError(
                    f"Scenario {s.id!r}: failed to build PDF report: {exc}"
                ) from None

    _write_json(out_dir / "project_scenarios.json", scenario_rows)
    write_project_outputs_metadata_full(
        out_dir,
        project=project,
        scenario_runs=[
            {
                "scenario": str(row.get("scenario", "")),
                "config_file": str(row.get("config_file", "")),
                "scenario_dir": str(row.get("scenario_dir", "")),
                "config_hash": str(row.get("config_hash", "")),
                "base_seed": _maybe_int(row.get("base_seed", 0)) or 0,
                "reused": bool(row.get("reused", False)),
            }
            for row in scenario_rows
        ],
        seed_override=seed,
        workers_override=workers,
    )

    # --- Compare (built from existing scenario run folders; no re-simulation) ---
    if project.compare.enabled:
        compare_scenarios = (
            project.compare.scenarios
            if project.compare.scenarios is not None
            else [s.id for s in project.scenarios]
        )
        if len(compare_scenarios) >= 2:
            compare_dir = out_dir / "compare"
            _ensure_output_dir(compare_dir, overwrite=True)

            compare_scenarios_dir = compare_dir / "scenarios"
            compare_scenarios_dir.mkdir(parents=True, exist_ok=True)

            compare_rows: list[dict[str, object]] = []
            risk_tables: dict[str, list[dict[str, object]]] = {}
            time_units: list[str] = []
            base_seeds: list[int] = []

            for sid in compare_scenarios:
                if sid not in scenario_out_dirs:
                    raise ProjectConfigError(f"compare: scenario not found: {sid!r}")
                src = scenario_out_dirs[sid]
                dst = compare_scenarios_dir / sid
                if dst.exists():
                    shutil.rmtree(dst)
                shutil.copytree(src, dst)

                summary = json.loads((src / "summary.json").read_text(encoding="utf-8"))
                meta = json.loads((src / "run_metadata.json").read_text(encoding="utf-8"))
                base_seeds.append(int(meta.get("base_seed", 0)))
                time_units.append(str(summary.get("time_step_unit", "years")))

                qx = quasi_extinction_from_summary(summary)
                compare_rows.append(
                    {
                        "scenario": sid,
                        "config_file": next(
                            (s.config for s in project.scenarios if s.id == sid), str(sid)
                        ),
                        "scenario_dir": str(Path("scenarios") / sid),
                        "config_hash": str(meta.get("config_hash", "")),
                        "base_seed": int(meta.get("base_seed", 0)),
                        "replicates": int(summary.get("replicates", 0)),
                        "quasi_extinction_criterion": str(qx.criterion),
                        "quasi_extinction_total_threshold": qx.total,
                        "quasi_extinction_female_threshold": qx.female,
                        "quasi_extinction_male_threshold": qx.male,
                        "quasi_extinction_probability": float(
                            summary.get("quasi_extinction_probability", float("nan"))
                        ),
                        "median_time_to_quasi_extinction": float(
                            summary.get("median_time_to_quasi_extinction", float("nan"))
                        ),
                        "mean_time_to_quasi_extinction": float(
                            summary.get("mean_time_to_quasi_extinction", float("nan"))
                        ),
                    }
                )

                # Used only for plotting.
                risk_rows = []
                risk_path = src / "risk_by_generation.csv"
                if risk_path.exists():
                    import pandas as pd

                    df = pd.read_csv(risk_path)
                    risk_rows = df.to_dict(orient="records")
                risk_tables[sid] = risk_rows

            # Seed strategy metadata.
            seed_strategy = "independent" if project.compare.independent_seeds else "existing_runs"
            common_base_seed: int | None = None
            if not project.compare.independent_seeds and base_seeds and len(set(base_seeds)) == 1:
                common_base_seed = base_seeds[0]
                seed_strategy = "config_seed_common"
            if project.compare.seed is not None:
                seed_strategy = "project_override"
                common_base_seed = int(project.compare.seed)

            # Write compare summary and metadata.
            import pandas as pd

            df_sum = pd.DataFrame(compare_rows)
            df_sum.to_csv(compare_dir / "comparison_summary.csv", index=False, float_format="%.6f")
            _write_json(compare_dir / "comparison_summary.json", compare_rows)
            _write_json(
                compare_dir / "compare_metadata.json",
                {
                    "package_version": __version__,
                    "output_schema_version": int(CURRENT_OUTPUT_SCHEMA_VERSION),
                    "seed_strategy": seed_strategy,
                    "common_base_seed": common_base_seed,
                    "scenarios": compare_rows,
                },
            )

            if not project.reporting.no_plots:
                plots_dir = compare_dir / "plots"
                plots_dir.mkdir(parents=True, exist_ok=True)
                import matplotlib.pyplot as plt

                fig, ax = plt.subplots(figsize=(8, 5))
                for sid in compare_scenarios:
                    rows = risk_tables.get(sid, [])
                    if not rows:
                        continue
                    df_r = pd.DataFrame(rows)
                    ax.plot(
                        df_r["generation"],
                        df_r["fraction_at_or_below_threshold"],
                        linewidth=2,
                        label=sid,
                    )
                ax.set_xlabel(_time_step_xlabel(time_units))
                ax.set_ylabel("Fraction at/below threshold")
                ax.set_title("Quasi-extinction risk over time")
                ax.legend()
                fig.tight_layout()
                fig.savefig(str(plots_dir / "risk_over_time.png"))
                plt.close(fig)

            if project.reporting.build_html:
                try:
                    build_html_report(
                        compare_dir,
                        compare_dir / "report_html",
                        overwrite=True,
                        no_plots=bool(project.reporting.no_plots),
                    )
                except (OSError, ValueError, ReportPackError) as exc:
                    raise ProjectRunError(f"compare: failed to build HTML report: {exc}") from None

            if project.reporting.build_pdf:
                try:
                    build_pdf_report(
                        compare_dir,
                        compare_dir / "report.pdf",
                        overwrite=True,
                        no_plots=bool(project.reporting.no_plots),
                    )
                except (OSError, ValueError, ReportPackError) as exc:
                    raise ProjectRunError(f"compare: failed to build PDF report: {exc}") from None

    # --- Sweeps and GSA (delegated to the existing CLI entrypoints) ---
    from . import cli as _cli

    for sw in project.sweeps:
        cfg_path = project.resolve_path(
            next((s.config for s in project.scenarios if s.id == sw.base_scenario), "")
        )
        sw_out = out_dir / "sweeps" / sw.id
        cmd = [
            "sweep",
            str(cfg_path),
            "--out",
            str(sw_out),
            "--param",
            str(sw.param),
            "--values",
        ]
        cmd += [_yaml_scalar_token(v) for v in sw.values]
        cmd += [
            "--workers",
            str(int(workers) if workers is not None else int(project.execution.workers)),
        ]
        cmd += ["--overwrite"]
        if project.reporting.no_plots:
            cmd.append("--no-plots")
        if seed is not None:
            cmd += ["--seed", str(int(seed))]
        elif sw.seed is not None:
            cmd += ["--seed", str(int(sw.seed))]
        if sw.independent_seeds:
            cmd.append("--independent-seeds")
        try:
            _cli.main(cmd)
        except SystemExit as exc:  # pragma: no cover
            raise ProjectRunError(f"sweep {sw.id!r} failed (exit {exc.code})") from None

    for g in project.gsa:
        cfg_path = project.resolve_path(
            next((s.config for s in project.scenarios if s.id == g.base_scenario), "")
        )
        spec_path = project.resolve_path(g.spec)
        g_out = out_dir / "gsa" / g.id
        cmd = [
            "gsa",
            str(cfg_path),
            "--spec",
            str(spec_path),
            "--out",
            str(g_out),
            "--workers",
            str(int(workers) if workers is not None else int(project.execution.workers)),
            "--overwrite",
        ]
        if project.reporting.no_plots:
            cmd.append("--no-plots")
        if seed is not None:
            cmd += ["--seed", str(int(seed))]
        elif g.seed is not None:
            cmd += ["--seed", str(int(g.seed))]
        if g.independent_seeds:
            cmd.append("--independent-seeds")
        try:
            _cli.main(cmd)
        except SystemExit as exc:  # pragma: no cover
            raise ProjectRunError(f"gsa {g.id!r} failed (exit {exc.code})") from None

    _emit(
        ProgressEvent(
            kind="project_done",
            current=len(project.scenarios),
            total=len(project.scenarios),
            message="Project complete",
        )
    )
    return out_dir


def _yaml_scalar_token(value: object) -> str:
    """Render a YAML scalar as a single command-line token (no newlines)."""
    text = yaml.safe_dump(value, sort_keys=True)
    lines = [ln for ln in text.splitlines() if ln.strip() and ln.strip() != "..."]
    if not lines:
        return "null"
    return lines[0]
