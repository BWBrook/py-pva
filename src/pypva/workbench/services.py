"""Domain services for the first local Py-PVA browser workbench slice.

This module deliberately contains no UI or shell calls.  It coordinates the
existing study bundle and project runner, keeping all mutable artifacts in a
caller-selected workspace outside the locked source tree.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import shutil
import tempfile
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from .._version import __version__
from ..io.read import read_run_outputs
from ..output_contract import required_run_files
from ..progress import ProgressCallback, ProgressEvent
from ..project import load_project
from ..project_output_contract import required_project_root_files
from ..study import StudyBundle

WORKBENCH_RECEIPT_SCHEMA = 1
TARGET_CONFIG = "configs/01_no_mgmt.yaml"
TARGET_PARAMETER = "model.catastrophe.events[id=cyclone].probability"
COMMON_SEED = 8727
TARGET_SCENARIO = "no_mgmt"


class WorkbenchError(ValueError):
    """Raised for a user-actionable workbench validation or workflow error."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _reject_symlink_ancestors(path: Path) -> None:
    """Reject a workspace whose existing parent chain contains symlinks."""
    current = path
    missing: list[Path] = []
    while not current.exists() and current != current.parent:
        missing.append(current)
        current = current.parent
    if current.is_symlink() or any(part.is_symlink() for part in missing):
        raise WorkbenchError("Workbench workspace path must not traverse symlinks")


def _write_json(path: Path, payload: object) -> None:
    if path.is_symlink():
        raise WorkbenchError(f"Refusing to overwrite symlinked receipt: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as handle:
        handle.write(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
        temporary = Path(handle.name)
    temporary.replace(path)


def _read_json_any(path: Path) -> Any:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise WorkbenchError(f"Could not read receipt or metadata: {path}") from exc
    return payload


def _read_json(path: Path) -> dict[str, Any]:
    payload = _read_json_any(path)
    if not isinstance(payload, dict):
        raise WorkbenchError(f"Expected a JSON object: {path}")
    return payload


def _flatten(value: object, prefix: str = "") -> dict[str, object]:
    if isinstance(value, dict):
        out: dict[str, object] = {}
        for key, child in value.items():
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            out.update(_flatten(child, child_prefix))
        return out
    if isinstance(value, list):
        out = {}
        for index, child in enumerate(value):
            selector = (
                f"[id={child['id']}]"
                if isinstance(child, dict) and isinstance(child.get("id"), str)
                else f"[{index}]"
            )
            out.update(_flatten(child, f"{prefix}{selector}"))
        return out
    return {prefix: value}


def _normalise_yaml(path: Path) -> dict[str, Any]:
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise WorkbenchError(f"Could not read YAML configuration: {path}") from exc
    if not isinstance(payload, dict):
        raise WorkbenchError(f"Expected YAML mapping: {path}")
    return payload


def _find_cyclone(payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
    model = payload.get("model")
    if not isinstance(model, dict):
        raise WorkbenchError("Target configuration has no model mapping")
    catastrophe = model.get("catastrophe")
    if not isinstance(catastrophe, dict):
        raise WorkbenchError("Target configuration has no catastrophe mapping")
    events = catastrophe.get("events")
    if not isinstance(events, list):
        raise WorkbenchError("Target configuration has no catastrophe event list")
    matches = [
        (index, event)
        for index, event in enumerate(events)
        if isinstance(event, dict) and event.get("id") == "cyclone"
    ]
    if len(matches) != 1:
        raise WorkbenchError("Target configuration must contain exactly one cyclone event")
    index, event = matches[0]
    return event, index


def _parameter_diff(canonical: StudyBundle, fork: StudyBundle) -> list[dict[str, object]]:
    diffs: list[dict[str, object]] = []
    common_paths = sorted(set(canonical.revision.files) | set(fork.revision.files))
    for relative in common_paths:
        if not relative.endswith((".yaml", ".yml")):
            continue
        left = canonical.root / relative
        right = fork.root / relative
        if not left.is_file() or not right.is_file():
            continue
        left_flat = _flatten(_normalise_yaml(left))
        right_flat = _flatten(_normalise_yaml(right))
        for path in sorted(set(left_flat) | set(right_flat)):
            if left_flat.get(path) != right_flat.get(path):
                diffs.append(
                    {
                        "file": relative,
                        "path": path,
                        "canonical": left_flat.get(path),
                        "fork": right_flat.get(path),
                    }
                )
    return diffs


@dataclass(frozen=True, slots=True)
class ForkArtifact:
    bundle: StudyBundle
    canonical_revision: str
    parameter_diff: dict[str, object]
    receipt_path: Path


@dataclass(frozen=True, slots=True)
class CompareArtifact:
    canonical_revision: str
    fork_revision: str
    parameter_diff: dict[str, object]
    compatibility: dict[str, bool]
    risk_by_generation: list[dict[str, object]]
    final_risk: list[dict[str, object]]
    trajectory_intervals: list[dict[str, object]]
    saturation_note: str
    receipt_path: Path


@dataclass(slots=True)
class JobState:
    job_id: str
    label: str
    status: str = "queued"
    phase: str = "queued"
    current: int = 0
    total: int = 1
    message: str = ""
    error: str | None = None
    result: object | None = None


class JobManager:
    """One-active-job executor with recoverable state for the UI."""

    def __init__(self) -> None:
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pva-workbench")
        self._lock = threading.Lock()
        self._jobs: dict[str, JobState] = {}
        self._active: str | None = None

    def start(
        self,
        label: str,
        operation: Callable[..., object],
        *,
        with_progress: bool = False,
    ) -> JobState:
        with self._lock:
            if self._active is not None and self._jobs[self._active].status in {
                "queued",
                "running",
            }:
                raise WorkbenchError("A workbench job is already running")
            state = JobState(job_id=uuid.uuid4().hex, label=label)
            self._jobs[state.job_id] = state
            self._active = state.job_id
            self._executor.submit(self._run, state.job_id, operation, with_progress)
            return dataclasses.replace(state)

    def _run(self, job_id: str, operation: Callable[..., object], with_progress: bool) -> None:
        with self._lock:
            state = self._jobs[job_id]
            state.status = "running"
            state.phase = "running"
        try:
            result = operation(self.progress_callback(job_id)) if with_progress else operation()
        except Exception as exc:
            with self._lock:
                state.status = "failed"
                state.phase = "error"
                state.error = str(exc)
                state.message = "Job failed; outputs were not marked complete."
                self._active = None
            return
        with self._lock:
            state.status = "completed"
            state.phase = "complete"
            state.current = state.total
            state.result = result
            state.message = "Completed"
            self._active = None

    def progress_callback(self, job_id: str) -> ProgressCallback:
        def update(event: ProgressEvent) -> None:
            with self._lock:
                state = self._jobs[job_id]
                if event.current is not None:
                    state.current = event.current
                if event.total is not None:
                    state.total = max(event.total, 1)
                if event.scenario:
                    state.phase = event.scenario
                if event.replicate is not None:
                    state.phase = f"{event.scenario or 'scenario'} · replicate {event.replicate}"
                if event.message:
                    state.message = event.message

        return update

    def get(self, job_id: str) -> JobState:
        with self._lock:
            if job_id not in self._jobs:
                raise WorkbenchError(f"Unknown workbench job: {job_id}")
            return dataclasses.replace(self._jobs[job_id])


class WorkbenchService:
    """Coordinates the locked canonical study and one bounded exploratory fork."""

    def __init__(self, study_path: str | Path, workspace: str | Path) -> None:
        raw_study = Path(study_path)
        if raw_study.is_symlink():
            raise WorkbenchError("Locked study path must not be a symlink")
        self.bundle = StudyBundle.load(raw_study)
        if self.bundle.state != "locked":
            raise WorkbenchError("Workbench source must be a locked study revision")

        raw_workspace = Path(workspace)
        if raw_workspace.is_symlink():
            raise WorkbenchError("Workbench workspace must not be a symlink")
        _reject_symlink_ancestors(raw_workspace)
        self.workspace = raw_workspace.resolve()
        if _inside(self.workspace, self.bundle.root) or _inside(self.bundle.root, self.workspace):
            raise WorkbenchError("Workbench workspace and locked study must not overlap")
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.revisions_dir = self.workspace / "revisions"
        self.receipts_dir = self.workspace / "receipts"
        self.comparisons_dir = self.workspace / "comparisons"
        for directory in (self.revisions_dir, self.receipts_dir, self.comparisons_dir):
            if directory.is_symlink():
                raise WorkbenchError("Workbench workspace payload directories must not be symlinks")
            directory.mkdir(exist_ok=True)
            if not directory.is_dir():
                raise WorkbenchError(f"Workbench workspace path is not a directory: {directory}")
        self.jobs = JobManager()

    @property
    def canonical_revision(self) -> str:
        return self.bundle.revision_id

    @property
    def canonical_status(self) -> str:
        return "LOCKED"

    def _revision_path(self, revision: str, role: str) -> Path:
        path = self.revisions_dir / revision / role
        if path.is_symlink():
            raise WorkbenchError("Revision destination must not be a symlink")
        if not _inside(path.resolve(), self.workspace):
            raise WorkbenchError("Unsafe revision workspace path")
        return path

    def _comparison_path(self, fork_revision: str) -> Path:
        path = self.comparisons_dir / f"{self.canonical_revision}__{fork_revision}"
        if path.is_symlink():
            raise WorkbenchError("Comparison destination must not be a symlink")
        if not _inside(path.resolve(), self.workspace):
            raise WorkbenchError("Unsafe comparison workspace path")
        return path

    def _receipt(self, path: Path) -> dict[str, Any] | None:
        if path.is_symlink():
            raise WorkbenchError("Workbench receipt must not be a symlink")
        return _read_json(path) if path.exists() else None

    def _receipt_path(self, kind: str, revision: str) -> Path:
        return self.receipts_dir / f"{kind}-{revision}.json"

    def _expected_scenarios(self, bundle: StudyBundle) -> list[str]:
        try:
            return [scenario.id for scenario in load_project(bundle.project_path).scenarios]
        except Exception as exc:
            raise WorkbenchError("Could not resolve the study scenario inventory") from exc

    def _validate_receipt(
        self,
        receipt: dict[str, Any],
        *,
        kind: str,
        bundle: StudyBundle,
        output: Path,
        hashes: dict[str, Any],
    ) -> None:
        required = {
            "receipt_schema_version",
            "kind",
            "study_id",
            "revision",
            "parent_revision",
            "status",
            "package_version",
            "seed",
            "output_path",
            "project_output_schema_version",
            "output_schema_version",
            "scenario_config_hashes",
            "project_metadata_hash",
            "project_scenarios_hash",
            "scenario_file_hashes",
            "scenario_output_schema_versions",
            "replicate_seeds",
        }
        missing = sorted(required - set(receipt))
        if missing:
            raise WorkbenchError(f"Run receipt is incomplete; missing {', '.join(missing)}")
        checks = {
            "receipt_schema_version": receipt["receipt_schema_version"] == WORKBENCH_RECEIPT_SCHEMA,
            "kind": receipt["kind"] == kind,
            "study_id": receipt["study_id"] == bundle.study_id,
            "revision": receipt["revision"] == bundle.revision_id,
            "parent_revision": receipt["parent_revision"] == bundle.revision.parent_revision,
            "status": receipt["status"] == bundle.revision.status,
            "package_version": receipt["package_version"] == __version__,
            "seed": receipt["seed"] == COMMON_SEED,
            "output_path": Path(str(receipt["output_path"])).resolve() == output.resolve(),
            "project_output_schema_version": receipt["project_output_schema_version"]
            == hashes["project_output_schema_version"],
            "output_schema_version": receipt["output_schema_version"]
            == hashes["output_schema_version"],
            "project_metadata_hash": receipt["project_metadata_hash"]
            == hashes["project_metadata_hash"],
            "project_scenarios_hash": receipt["project_scenarios_hash"]
            == hashes["project_scenarios_hash"],
            "scenario_config_hashes": receipt["scenario_config_hashes"]
            == hashes["scenario_config_hashes"],
            "scenario_file_hashes": receipt["scenario_file_hashes"]
            == hashes["scenario_file_hashes"],
            "scenario_output_schema_versions": receipt["scenario_output_schema_versions"]
            == hashes["scenario_output_schema_versions"],
            "replicate_seeds": receipt["replicate_seeds"] == hashes["replicate_seeds"],
        }
        failed = [name for name, valid in checks.items() if not valid]
        if failed:
            raise WorkbenchError(f"Run receipt validation failed: {', '.join(failed)}")

    def _validate_run(
        self, bundle: StudyBundle, output: Path, receipt: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Validate a complete project output and its receipt before reuse/display."""
        if output.is_symlink() or not _inside(output.resolve(), self.workspace):
            raise WorkbenchError("Run output must be a non-symlink path inside the workspace")
        if not output.is_dir():
            raise WorkbenchError(f"Run output is incomplete: {output}")
        project_metadata = _read_json(output / "project_metadata.json")
        project_version = project_metadata.get("project_output_schema_version")
        output_version = project_metadata.get("output_schema_version")
        if not isinstance(project_version, int) or not isinstance(output_version, int):
            raise WorkbenchError("Run output is missing explicit project/output schema versions")
        for filename in required_project_root_files(project_version):
            if not (output / filename).is_file() or (output / filename).is_symlink():
                raise WorkbenchError(f"Run output is missing project contract file: {filename}")
        scenario_inventory = _read_json_any(output / "project_scenarios.json")
        if not isinstance(scenario_inventory, list) or not all(
            isinstance(row, dict) for row in scenario_inventory
        ):
            raise WorkbenchError("project_scenarios.json must contain scenario objects")
        expected_scenarios = self._expected_scenarios(bundle)
        actual_scenarios = [str(row.get("scenario", "")) for row in scenario_inventory]
        if actual_scenarios != expected_scenarios:
            raise WorkbenchError(
                "Run scenario inventory mismatch: "
                f"expected {expected_scenarios}, got {actual_scenarios}"
            )
        root_meta = project_metadata
        lineage = [
            x for x in [bundle.revision.parent_revision, bundle.revision_id] if x is not None
        ]
        if (
            root_meta.get("study_id") != bundle.study_id
            or root_meta.get("study_revision") != bundle.revision_id
        ):
            raise WorkbenchError("Run output study identity does not match the bundle revision")
        if root_meta.get("study_lineage") != lineage:
            raise WorkbenchError("Run output study lineage does not match the bundle revision")
        scenario_hashes: dict[str, str] = {}
        scenario_file_hashes: dict[str, dict[str, str]] = {}
        scenario_output_schema_versions: dict[str, int] = {}
        replicate_seeds: list[int] | None = None
        no_mgmt_shape: dict[str, Any] | None = None
        for row in scenario_inventory:
            scenario = str(row["scenario"])
            scenario_dir = output / str(row.get("scenario_dir", ""))
            if scenario_dir.is_symlink() or not _inside(scenario_dir.resolve(), output.resolve()):
                raise WorkbenchError(f"Scenario output path is unsafe: {scenario}")
            run_metadata_path = scenario_dir / "run_metadata.json"
            run_metadata = _read_json(run_metadata_path)
            schema = run_metadata.get("output_schema_version")
            if not isinstance(schema, int):
                raise WorkbenchError(f"Scenario {scenario} is missing output schema version")
            scenario_output_schema_versions[scenario] = schema
            for filename in required_run_files(schema):
                path = scenario_dir / filename
                if path.is_symlink() or not path.is_file():
                    raise WorkbenchError(
                        f"Scenario {scenario} is missing run contract file: {filename}"
                    )
            config_file = str(row.get("config_file", ""))
            config_path = bundle.root / config_file
            if (
                config_path.is_symlink()
                or not config_path.is_file()
                or not _inside(config_path.resolve(), bundle.root.resolve())
            ):
                raise WorkbenchError(
                    f"Scenario {scenario} config path is not a declared in-bundle file"
                )
            try:
                from ..config import load_config

                expected_hash = load_config(config_path).config_hash()
            except Exception as exc:
                raise WorkbenchError(f"Could not validate config hash for {scenario}") from exc
            if (
                row.get("config_hash") != expected_hash
                or run_metadata.get("config_hash") != expected_hash
            ):
                raise WorkbenchError(
                    f"Scenario {scenario} config hash is not bound to the study revision"
                )
            if (
                run_metadata.get("study_id") != bundle.study_id
                or run_metadata.get("study_revision") != bundle.revision_id
            ):
                raise WorkbenchError(
                    f"Scenario {scenario} study metadata does not match the bundle revision"
                )
            if run_metadata.get("study_lineage") != lineage:
                raise WorkbenchError(
                    f"Scenario {scenario} lineage does not match the bundle revision"
                )
            scenario_hashes[scenario] = expected_hash
            scenario_file_hashes[scenario] = {
                filename: _sha256(scenario_dir / filename)
                for filename in [
                    "config.normalized.yaml",
                    "run_metadata.json",
                    "summary.json",
                    "trajectories.csv",
                    "risk_by_generation.csv",
                ]
            }
            result = read_run_outputs(scenario_dir)
            metadata = result.metadata.to_dict()
            seeds = metadata.get("replicate_seeds", [])
            if not isinstance(seeds, list) or len(seeds) != int(row.get("replicates", 0)):
                raise WorkbenchError(f"Scenario {scenario} replicate seed schedule is incomplete")
            if replicate_seeds is None:
                replicate_seeds = [int(seed) for seed in seeds]
            elif [int(seed) for seed in seeds] != replicate_seeds:
                raise WorkbenchError("Scenario replicate seed schedules disagree")
            if scenario == TARGET_SCENARIO:
                no_mgmt_shape = self._validate_no_mgmt_shape(scenario_dir, result, row)
        if no_mgmt_shape is None or replicate_seeds is None:
            raise WorkbenchError("Run output does not contain a validated no_mgmt scenario")
        hashes = {
            "project_output_schema_version": project_version,
            "output_schema_version": output_version,
            "project_metadata_hash": _sha256(output / "project_metadata.json"),
            "project_scenarios_hash": _sha256(output / "project_scenarios.json"),
            "scenario_config_hashes": scenario_hashes,
            "scenario_file_hashes": scenario_file_hashes,
            "scenario_output_schema_versions": scenario_output_schema_versions,
            "replicate_seeds": replicate_seeds,
            "scenario_inventory": expected_scenarios,
        }
        if receipt is not None:
            self._validate_receipt(
                receipt,
                kind="run",
                bundle=bundle,
                output=output,
                hashes=hashes,
            )
        hashes["project_metadata"] = project_metadata
        hashes["scenario_inventory"] = scenario_inventory
        hashes["no_mgmt"] = no_mgmt_shape
        return hashes

    def _validate_no_mgmt_shape(
        self, scenario_dir: Path, result: Any, row: dict[str, Any]
    ) -> dict[str, Any]:
        trajectories = pd.read_csv(scenario_dir / "trajectories.csv")
        required_columns = {"replicate", "generation", "female", "male", "total"}
        if set(trajectories.columns) != required_columns:
            raise WorkbenchError("no_mgmt trajectories have an unexpected column shape")
        if len(trajectories) != 1000 * 41:
            raise WorkbenchError("no_mgmt trajectories do not contain 1,000 x 41 records")
        if set(trajectories["replicate"]) != set(range(1000)):
            raise WorkbenchError("no_mgmt trajectories do not contain exactly 1,000 replicate IDs")
        for replicate, values in trajectories.groupby("replicate"):
            if list(values["generation"]) != list(range(41)):
                raise WorkbenchError(
                    f"no_mgmt replicate {replicate} generation coverage is incomplete"
                )
        numeric = trajectories[["female", "male", "total"]].to_numpy(dtype=float)
        if not all(math.isfinite(float(value)) for value in numeric.ravel()) or not bool(
            (numeric >= 0).all()
        ):
            raise WorkbenchError("no_mgmt trajectories contain non-finite or negative values")
        if not bool((trajectories["total"] == trajectories["female"] + trajectories["male"]).all()):
            raise WorkbenchError("no_mgmt total is not female + male")
        risk = pd.read_csv(scenario_dir / "risk_by_generation.csv")
        if list(risk["generation"]) != list(range(41)):
            raise WorkbenchError("no_mgmt risk generations are incomplete")
        values = risk["fraction_at_or_below_threshold"].to_numpy(dtype=float)
        if not all(math.isfinite(float(value)) for value in values) or not bool(
            ((values >= 0) & (values <= 1)).all()
        ):
            raise WorkbenchError("no_mgmt risk values are non-finite or outside [0,1]")
        summary = _read_json(scenario_dir / "summary.json")
        if (
            summary.get("replicates") != 1000
            or summary.get("quasi_extinction", {}).get("total") != 0
        ):
            raise WorkbenchError("no_mgmt summary does not match the locked comparison design")
        median_time = summary.get("median_time_to_quasi_extinction")
        if not isinstance(median_time, (int, float)) or not math.isfinite(float(median_time)):
            raise WorkbenchError("no_mgmt summary is missing a finite simulated extinction time")
        return {
            "replicates": 1000,
            "horizon": 40,
            "median_time_to_quasi_extinction": median_time,
            "result_summary": result.summary,
        }

    def load_fork(self, revision: str) -> ForkArtifact:
        """Reopen a persisted fork receipt after a server restart."""
        receipt_path = self._receipt_path("fork", revision)
        receipt = self._receipt(receipt_path)
        if receipt is None:
            raise WorkbenchError(f"No persisted fork receipt for revision {revision}")
        raw_bundle_path = receipt.get("bundle_path")
        if not isinstance(raw_bundle_path, str):
            raise WorkbenchError("Fork receipt has no bundle path")
        bundle_path = Path(raw_bundle_path).resolve()
        if not _inside(bundle_path, self.workspace):
            raise WorkbenchError("Persisted fork bundle is outside the workbench workspace")
        bundle = StudyBundle.load(bundle_path)
        if bundle.revision.parent_revision != self.canonical_revision:
            raise WorkbenchError(
                "Persisted fork parent does not match the locked canonical revision"
            )
        diff = receipt.get("parameter_diff")
        if not isinstance(diff, dict):
            raise WorkbenchError("Fork receipt has no parameter diff")
        artifact = ForkArtifact(bundle, self.canonical_revision, dict(diff), receipt_path)
        self._validate_fork_artifact(artifact)
        return artifact

    def latest_fork(self) -> ForkArtifact | None:
        """Return the most recently persisted working fork, if present."""
        receipts = sorted(
            (
                path
                for path in self.receipts_dir.glob("fork-*.json")
                if not path.name.startswith("fork-run-")
            ),
            key=lambda p: p.stat().st_mtime,
        )
        for path in reversed(receipts):
            revision = path.stem.removeprefix("fork-")
            return self.load_fork(revision)
        return None

    def cached_run_valid(self, bundle: StudyBundle, role: str, receipt_kind: str) -> bool:
        output = self._revision_path(bundle.revision_id, role)
        receipt_path = self._receipt_path(receipt_kind, bundle.revision_id)
        if receipt_path.is_symlink():
            raise WorkbenchError("Workbench receipt must not be a symlink")
        if not output.exists() and not receipt_path.exists():
            return False
        if output.exists() != receipt_path.exists():
            raise WorkbenchError(f"Cached {role} is incomplete; refusing to display it as complete")
        self._validate_run(bundle, output, self._receipt(receipt_path))
        return True

    def reproduce(self, progress: ProgressCallback | None = None) -> Path:
        output = self._revision_path(self.canonical_revision, "canonical-run")
        receipt_path = self._receipt_path("canonical", self.canonical_revision)
        if output.exists() and receipt_path.exists():
            self._validate_run(self.bundle, output, self._receipt(receipt_path))
            return output
        if output.exists() or receipt_path.exists():
            raise WorkbenchError("Canonical output path is incomplete; refusing overwrite")
        output.parent.mkdir(parents=True, exist_ok=True)
        result = self.bundle.run(output, seed=COMMON_SEED, overwrite=False, progress=progress)
        receipt = self._run_receipt(self.bundle, result, output, "canonical reference translation")
        _write_json(receipt_path, receipt)
        return result

    def create_fork(self, cyclone_probability: float) -> ForkArtifact:
        probability = float(cyclone_probability)
        if not 0.0 <= probability <= 1.0:
            raise WorkbenchError("Annual cyclone probability must be between 0 and 1")
        pending = self.workspace / f".pending-fork-{uuid.uuid4().hex}"
        fork = self.bundle.fork(pending)
        config_path = fork.root / TARGET_CONFIG
        payload = _normalise_yaml(config_path)
        event, _ = _find_cyclone(payload)
        event["probability"] = probability
        config_path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
        edited = StudyBundle.load(pending, verify=False).refresh()
        diffs = _parameter_diff(self.bundle, edited)
        expected_path = f"{TARGET_CONFIG}:{TARGET_PARAMETER}"
        if len(diffs) != 1 or str(diffs[0]["file"]) + ":" + str(diffs[0]["path"]) != expected_path:
            raise WorkbenchError(
                "Exploratory fork must contain exactly one semantic parameter difference"
            )
        final_dir = self._revision_path(edited.revision_id, "fork-bundle")
        if final_dir.exists():
            raise WorkbenchError("Fork revision path already exists; refusing overwrite")
        final_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(edited.root), str(final_dir))
        final = StudyBundle.load(final_dir)
        diff = {
            "label": "Annual cyclone probability",
            "assumption": "exploratory sensitivity assumption",
            "file": diffs[0]["file"],
            "path": diffs[0]["path"],
            "canonical": diffs[0]["canonical"],
            "fork": diffs[0]["fork"],
        }
        receipt_path = self._receipt_path("fork", final.revision_id)
        _write_json(
            receipt_path,
            {
                "receipt_schema_version": WORKBENCH_RECEIPT_SCHEMA,
                "kind": "exploratory_fork",
                "study_id": final.study_id,
                "revision": final.revision_id,
                "parent_revision": final.revision.parent_revision,
                "status": "WORKING",
                "source_commit": final.revision.metadata.get("source_commit"),
                "parameter_diff": diff,
                "bundle_path": str(final.root),
            },
        )
        return ForkArtifact(final, self.canonical_revision, diff, receipt_path)

    def _validate_fork_artifact(self, fork: ForkArtifact) -> ForkArtifact:
        if not isinstance(fork, ForkArtifact):
            raise WorkbenchError("Workbench run and compare require a verified ForkArtifact")
        bundle = StudyBundle.load(fork.bundle.root)
        if bundle.state != "working" or bundle.revision.parent_revision != self.canonical_revision:
            raise WorkbenchError(
                "Fork must be a working direct child of the locked canonical revision"
            )
        if not _inside(bundle.root, self.workspace) or bundle.root.is_symlink():
            raise WorkbenchError("Fork bundle must be confined to the workbench workspace")
        expected_receipt = self._receipt_path("fork", bundle.revision_id)
        if (
            expected_receipt.is_symlink()
            or fork.receipt_path.is_symlink()
            or fork.receipt_path.resolve() != expected_receipt.resolve()
            or not expected_receipt.is_file()
        ):
            raise WorkbenchError("Fork receipt path is not the expected confined receipt")
        receipt = self._receipt(expected_receipt)
        if receipt is None or receipt.get("kind") != "exploratory_fork":
            raise WorkbenchError("Fork receipt is missing or has the wrong kind")
        expected_identity = {
            "receipt_schema_version": WORKBENCH_RECEIPT_SCHEMA,
            "study_id": bundle.study_id,
            "revision": bundle.revision_id,
            "parent_revision": self.canonical_revision,
            "status": "WORKING",
            "bundle_path": str(bundle.root),
        }
        if any(receipt.get(key) != value for key, value in expected_identity.items()):
            raise WorkbenchError("Fork receipt identity does not match the verified bundle")
        diffs = _parameter_diff(self.bundle, bundle)
        expected = f"{TARGET_CONFIG}:{TARGET_PARAMETER}"
        if len(diffs) != 1 or f"{diffs[0]['file']}:{diffs[0]['path']}" != expected:
            raise WorkbenchError(
                "Fork must contain exactly one cyclone-probability semantic difference"
            )
        canonical_value = diffs[0]["canonical"]
        fork_value = diffs[0]["fork"]
        if canonical_value != 0.04 or not isinstance(fork_value, (int, float)):
            raise WorkbenchError("Fork does not preserve canonical cyclone probability 0.04")
        if not 0.0 <= float(fork_value) <= 1.0 or float(fork_value) == 0.04:
            raise WorkbenchError("Fork cyclone probability must be one distinct value in [0, 1]")
        computed = {
            "label": "Annual cyclone probability",
            "assumption": "exploratory sensitivity assumption",
            "file": diffs[0]["file"],
            "path": diffs[0]["path"],
            "canonical": canonical_value,
            "fork": fork_value,
        }
        if (
            receipt.get("parent_revision") != self.canonical_revision
            or receipt.get("parameter_diff") != computed
        ):
            raise WorkbenchError("Fork receipt does not agree with the verified bundle diff")
        if fork.parameter_diff != computed:
            raise WorkbenchError(
                "Fork artifact parameter diff does not agree with its verified bundle"
            )
        return ForkArtifact(bundle, self.canonical_revision, computed, expected_receipt)

    def run_fork(self, fork: ForkArtifact, progress: ProgressCallback | None = None) -> Path:
        verified = self._validate_fork_artifact(fork)
        bundle = verified.bundle
        if bundle.revision.parent_revision != self.canonical_revision:
            raise WorkbenchError(
                "Fork parent revision does not match the locked canonical revision"
            )
        output = self._revision_path(bundle.revision_id, "fork-run")
        receipt_path = self._receipt_path("fork-run", bundle.revision_id)
        if output.exists() and receipt_path.exists():
            self._validate_run(bundle, output, self._receipt(receipt_path))
            return output
        if output.exists() or receipt_path.exists():
            raise WorkbenchError("Fork output path is incomplete; refusing overwrite")
        output.parent.mkdir(parents=True, exist_ok=True)
        result = bundle.run(output, seed=COMMON_SEED, overwrite=False, progress=progress)
        receipt = self._run_receipt(bundle, result, output, "exploratory fork")
        _write_json(receipt_path, receipt)
        return result

    def compare(self, fork: ForkArtifact) -> CompareArtifact:
        verified_fork = self._validate_fork_artifact(fork)
        fork_bundle = verified_fork.bundle
        if fork_bundle.revision.parent_revision != self.canonical_revision:
            raise WorkbenchError(
                "Only a direct fork of the locked canonical revision can be compared"
            )
        canonical_output = self._revision_path(self.canonical_revision, "canonical-run")
        fork_output = self._revision_path(fork_bundle.revision_id, "fork-run")
        canonical_receipt = self._receipt(self._receipt_path("canonical", self.canonical_revision))
        fork_receipt = self._receipt(self._receipt_path("fork-run", fork_bundle.revision_id))
        if canonical_receipt is None or fork_receipt is None:
            raise WorkbenchError("Reproduce the canonical study and run the fork before comparing")
        canonical = self._validate_run(self.bundle, canonical_output, canonical_receipt)
        forked = self._validate_run(fork_bundle, fork_output, fork_receipt)
        if canonical is None or forked is None:
            raise WorkbenchError("Reproduce the canonical study and run the fork before comparing")
        canonical_scenario = self._scenario(canonical_output)
        fork_scenario = self._scenario(fork_output)
        compatibility = self._compatibility(canonical_scenario, fork_scenario)
        if not all(compatibility.values()):
            raise WorkbenchError(f"Matched-design compatibility checks failed: {compatibility}")
        parameter_diff = verified_fork.parameter_diff
        risk = self._risk_by_generation(canonical_scenario, fork_scenario)
        replicates = int(canonical_scenario["summary"].get("replicates", 0))
        final = self._final_risk(
            risk, replicates, canonical_scenario["summary"], fork_scenario["summary"]
        )
        trajectories = self._trajectory_intervals(canonical_scenario, fork_scenario)
        saturated = all(float(str(row["probability"])) >= 1.0 for row in final)
        comparison_dir = self._comparison_path(fork_bundle.revision_id)
        if comparison_dir.exists():
            comparison_path = comparison_dir / "comparison.json"
            if not comparison_path.exists():
                raise WorkbenchError("Comparison path is incomplete; refusing overwrite")
        comparison_dir.mkdir(parents=True, exist_ok=True)
        receipt_path = comparison_dir / "comparison.json"
        _write_json(
            receipt_path,
            {
                "receipt_schema_version": WORKBENCH_RECEIPT_SCHEMA,
                "kind": "within_model_sensitivity_comparison",
                "canonical_revision": self.canonical_revision,
                "fork_revision": fork_bundle.revision_id,
                "parent_revision": fork_bundle.revision.parent_revision,
                "parameter_diff": parameter_diff,
                "compatibility": compatibility,
                "source_commit": self.bundle.revision.metadata.get("source_commit"),
                "canonical_output": str(canonical_output),
                "fork_output": str(fork_output),
                "key_output_hashes": {
                    "canonical_trajectories": _sha256(canonical_scenario["trajectories"]),
                    "fork_trajectories": _sha256(fork_scenario["trajectories"]),
                    "canonical_risk": _sha256(canonical_scenario["risk"]),
                    "fork_risk": _sha256(fork_scenario["risk"]),
                },
                "risk_by_generation": risk,
                "final_risk": final,
                "trajectory_intervals": trajectories,
                "language": (
                    "within-model sensitivity comparison; not empirical validation "
                    "or a causal estimate"
                ),
            },
        )
        return CompareArtifact(
            self.canonical_revision,
            fork_bundle.revision_id,
            parameter_diff,
            compatibility,
            risk,
            final,
            trajectories,
            (
                "Terminal literal-extinction risk is saturated at 1.0 in both revisions; timing is "
                "shown separately."
                if saturated
                else (
                    "Terminal literal-extinction risk is not saturated; timing is shown separately."
                )
            ),
            receipt_path,
        )

    def _run_receipt(
        self, bundle: StudyBundle, _result: object, output: Path, label: str
    ) -> dict[str, Any]:
        hashes = self._validate_run(bundle, output)
        metadata = hashes["project_metadata"]
        return {
            "receipt_schema_version": WORKBENCH_RECEIPT_SCHEMA,
            "kind": "run",
            "label": label,
            "study_id": bundle.study_id,
            "revision": bundle.revision_id,
            "parent_revision": bundle.revision.parent_revision,
            "status": bundle.revision.status,
            "source_commit": bundle.revision.metadata.get("source_commit"),
            "package_version": __version__,
            "project_output_schema_version": metadata.get("project_output_schema_version"),
            "output_schema_version": metadata.get("output_schema_version"),
            "seed": COMMON_SEED,
            "scenario_config_hashes": hashes["scenario_config_hashes"],
            "project_metadata_hash": hashes["project_metadata_hash"],
            "project_scenarios_hash": hashes["project_scenarios_hash"],
            "scenario_file_hashes": hashes["scenario_file_hashes"],
            "scenario_output_schema_versions": hashes["scenario_output_schema_versions"],
            "replicate_seeds": hashes["replicate_seeds"],
            "output_path": str(output),
        }

    def _scenario(self, output: Path) -> dict[str, Any]:
        scenario_dir = output / "scenarios" / TARGET_SCENARIO
        if not scenario_dir.is_dir():
            raise WorkbenchError("Required no_mgmt scenario output is missing")
        return {
            "scenario": TARGET_SCENARIO,
            "root": output,
            "root_meta": _read_json(output / "project_metadata.json"),
            "metadata": _read_json(scenario_dir / "run_metadata.json"),
            "summary": _read_json(scenario_dir / "summary.json"),
            "config": _normalise_yaml(scenario_dir / "config.normalized.yaml"),
            "config_hash": str(
                _read_json(scenario_dir / "run_metadata.json").get("config_hash", "")
            ),
            "trajectories": scenario_dir / "trajectories.csv",
            "risk": scenario_dir / "risk_by_generation.csv",
        }

    def _compatibility(self, canonical: dict[str, Any], fork: dict[str, Any]) -> dict[str, bool]:
        cmeta, fmeta = canonical["metadata"], fork["metadata"]
        c_sim = canonical["config"].get("simulation", {})
        f_sim = fork["config"].get("simulation", {})
        c_seeds = cmeta.get("replicate_seeds")
        f_seeds = fmeta.get("replicate_seeds")
        c_quasi = c_sim.get("quasi_extinction")
        f_quasi = f_sim.get("quasi_extinction")
        return {
            "scenario": canonical.get("scenario") == TARGET_SCENARIO
            and fork.get("scenario") == TARGET_SCENARIO,
            "replicates": canonical["summary"].get("replicates") == 1000
            and fork["summary"].get("replicates") == 1000,
            "horizon": c_sim.get("time_steps") == 40 and f_sim.get("time_steps") == 40,
            "seed": cmeta.get("base_seed") == COMMON_SEED
            and fmeta.get("base_seed") == COMMON_SEED
            and isinstance(c_seeds, list)
            and c_seeds == f_seeds
            and len(c_seeds) == 1000,
            "literal_extinction": isinstance(c_quasi, dict)
            and isinstance(f_quasi, dict)
            and c_quasi.get("total") == 0
            and f_quasi.get("total") == 0
            and c_quasi == f_quasi,
            "time_unit": c_sim.get("time_step_unit") == f_sim.get("time_step_unit") == "years",
            "package_version": cmeta.get("package_version")
            == fmeta.get("package_version")
            == __version__,
            "output_schema": cmeta.get("output_schema_version")
            == fmeta.get("output_schema_version"),
            "project_output_schema": canonical["root_meta"].get("project_output_schema_version")
            == fork["root_meta"].get("project_output_schema_version"),
            "config_hash": canonical["config_hash"] != ""
            and fork["config_hash"] != ""
            and canonical["config_hash"] != fork["config_hash"],
        }

    def _risk_by_generation(
        self, canonical: dict[str, Any], fork: dict[str, Any]
    ) -> list[dict[str, object]]:
        left = pd.read_csv(canonical["risk"])
        right = pd.read_csv(fork["risk"])
        merged = left.merge(right, on="generation", suffixes=("_canonical", "_fork"), how="outer")
        rows: list[dict[str, object]] = []
        for row in merged.sort_values("generation").itertuples(index=False):
            rows.append(
                {
                    "generation": int(row.generation),
                    "canonical": float(row.fraction_at_or_below_threshold_canonical),
                    "fork": float(row.fraction_at_or_below_threshold_fork),
                }
            )
        return rows

    def _final_risk(
        self,
        risk: list[dict[str, object]],
        replicates: int,
        canonical_summary: dict[str, Any] | None = None,
        fork_summary: dict[str, Any] | None = None,
    ) -> list[dict[str, object]]:
        if not risk:
            return []
        final = risk[-1]
        rows: list[dict[str, object]] = []
        n = max(int(replicates), 1)
        z = 1.96
        summaries = {"canonical": canonical_summary or {}, "fork": fork_summary or {}}
        for label in ("canonical", "fork"):
            probability = float(str(final[label]))
            denominator = 1.0 + z**2 / n
            centre = (probability + z**2 / (2.0 * n)) / denominator
            half = (
                z
                * (probability * (1.0 - probability) / n + z**2 / (4.0 * n**2)) ** 0.5
                / denominator
            )
            rows.append(
                {
                    "revision": label,
                    "probability": probability,
                    "interval_method": "95% Wilson Monte Carlo interval",
                    "median_time_to_quasi_extinction": summaries[label].get(
                        "median_time_to_quasi_extinction"
                    ),
                    "monte_carlo_interval": [
                        max(0.0, centre - half),
                        min(1.0, centre + half),
                    ],
                }
            )
        return rows

    def _trajectory_intervals(
        self, canonical: dict[str, Any], fork: dict[str, Any]
    ) -> list[dict[str, object]]:
        left = pd.read_csv(canonical["trajectories"])
        right = pd.read_csv(fork["trajectories"])
        rows: list[dict[str, object]] = []
        for label, table in (("canonical", left), ("fork", right)):
            grouped = table.groupby("generation")["total"]
            for generation, values in grouped:
                rows.append(
                    {
                        "revision": label,
                        "generation": int(generation),
                        "median": float(values.median()),
                        "q025": float(values.quantile(0.025)),
                        "q975": float(values.quantile(0.975)),
                    }
                )
        return rows
