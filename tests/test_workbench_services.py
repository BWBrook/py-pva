from __future__ import annotations

import json
import shutil
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from pypva.progress import ProgressEvent
from pypva.workbench.services import WorkbenchError, WorkbenchService


@pytest.fixture
def woodhen_copy(tmp_path: Path) -> tuple[Path, Path]:
    source = Path(__file__).parents[1] / "studies" / "woodhen"
    copied = tmp_path / "woodhen"
    shutil.copytree(source, copied)
    return copied, tmp_path / "workspace"


def test_locked_source_is_immutable_and_fork_is_single_field(
    woodhen_copy: tuple[Path, Path],
) -> None:
    source, workspace = woodhen_copy
    before = {
        path.relative_to(source).as_posix(): path.read_bytes()
        for path in source.rglob("*")
        if path.is_file()
    }
    service = WorkbenchService(source, workspace)
    fork = service.create_fork(0.08)
    assert fork.bundle.state == "working"
    assert fork.bundle.revision.parent_revision == service.canonical_revision
    assert fork.parameter_diff["path"] == ("model.catastrophe.events[id=cyclone].probability")
    assert fork.parameter_diff["canonical"] == 0.04
    assert fork.parameter_diff["fork"] == 0.08
    after = {
        path.relative_to(source).as_posix(): path.read_bytes()
        for path in source.rglob("*")
        if path.is_file()
    }
    assert before == after


def test_workspace_overlap_and_unsafe_fork_are_rejected(woodhen_copy: tuple[Path, Path]) -> None:
    source, workspace = woodhen_copy
    with pytest.raises(WorkbenchError, match="overlap"):
        WorkbenchService(source, source / "workspace")
    service = WorkbenchService(source, workspace)
    assert service.workspace != source


def test_corrupt_cached_run_is_not_restored_as_complete(
    woodhen_copy: tuple[Path, Path],
) -> None:
    source, workspace = woodhen_copy
    service = WorkbenchService(source, workspace)
    output = service._revision_path(service.canonical_revision, "canonical-run")
    output.mkdir(parents=True)
    service._receipt_path("canonical", service.canonical_revision).write_text(
        "{}", encoding="utf-8"
    )
    with pytest.raises(WorkbenchError, match=r"receipt validation|incomplete|Could not read"):
        service.cached_run_valid(service.bundle, "canonical-run", "canonical")


def test_symlinked_cached_receipt_is_not_restored_as_complete(
    woodhen_copy: tuple[Path, Path],
) -> None:
    source, workspace = woodhen_copy
    service = WorkbenchService(source, workspace)
    receipt_path = service._receipt_path("canonical", service.canonical_revision)
    external = workspace.parent / "external-receipt.json"
    external.write_text("{}", encoding="utf-8")
    receipt_path.symlink_to(external)
    with pytest.raises(WorkbenchError, match="receipt must not be a symlink"):
        service.cached_run_valid(service.bundle, "canonical-run", "canonical")


def test_workspace_payload_symlink_is_rejected(woodhen_copy: tuple[Path, Path]) -> None:
    source, workspace = woodhen_copy
    workspace.mkdir()
    external = workspace.parent / "external-workbench"
    external.mkdir()
    (workspace / "revisions").symlink_to(external, target_is_directory=True)
    with pytest.raises(WorkbenchError, match="must not be symlinks"):
        WorkbenchService(source, workspace)


def test_comparison_leaf_symlink_is_rejected(woodhen_copy: tuple[Path, Path]) -> None:
    source, workspace = woodhen_copy
    service = WorkbenchService(source, workspace)
    external = workspace.parent / "comparison-target"
    external.mkdir()
    leaf = service.comparisons_dir / f"{service.canonical_revision}__tampered"
    leaf.symlink_to(external, target_is_directory=True)
    with pytest.raises(WorkbenchError, match="Comparison destination"):
        service._comparison_path("tampered")


def test_receipt_persists_and_reopen_keeps_lineage(woodhen_copy: tuple[Path, Path]) -> None:
    source, workspace = woodhen_copy
    service = WorkbenchService(source, workspace)
    fork = service.create_fork(0.12)
    receipt = json.loads(fork.receipt_path.read_text(encoding="utf-8"))
    assert receipt["status"] == "WORKING"
    assert receipt["parent_revision"] == service.canonical_revision
    reopened = WorkbenchService(source, workspace)
    persisted = json.loads(fork.receipt_path.read_text(encoding="utf-8"))
    assert persisted["revision"] == fork.bundle.revision_id
    assert reopened.canonical_revision == service.canonical_revision


def test_fork_receipt_identity_is_bound_to_verified_bundle(
    woodhen_copy: tuple[Path, Path],
) -> None:
    source, workspace = woodhen_copy
    service = WorkbenchService(source, workspace)
    fork = service.create_fork(0.08)
    receipt = json.loads(fork.receipt_path.read_text(encoding="utf-8"))
    receipt["study_id"] = "tampered-study"
    fork.receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    with pytest.raises(WorkbenchError, match="receipt identity"):
        service.load_fork(fork.bundle.revision_id)


def test_tampered_fork_artifact_and_multi_change_are_rejected(
    woodhen_copy: tuple[Path, Path],
) -> None:
    source, workspace = woodhen_copy
    service = WorkbenchService(source, workspace)
    fork = service.create_fork(0.08)
    forged = replace(fork, parameter_diff={**fork.parameter_diff, "fork": 0.09})
    with pytest.raises(WorkbenchError, match="parameter diff"):
        service.run_fork(forged)
    config = fork.bundle.root / "configs/02_pig_control.yaml"
    payload = yaml.safe_load(config.read_text(encoding="utf-8"))
    payload["model"]["population"]["carrying_capacity"] += 1
    config.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    edited = fork.bundle.refresh()
    forged_multi = replace(fork, bundle=edited)
    with pytest.raises(WorkbenchError, match="receipt path"):
        service.run_fork(forged_multi)


def test_fabricated_compatibility_cannot_pass(tmp_path: Path) -> None:
    source = Path(__file__).parents[1] / "studies" / "woodhen"
    service = WorkbenchService(source, tmp_path / "workspace")
    two_row = {
        "scenario": "no_mgmt",
        "metadata": {"base_seed": 8727, "replicate_seeds": [1, 2], "package_version": "x"},
        "summary": {"replicates": 2},
        "config": {"simulation": {"time_steps": 40, "quasi_extinction": {"total": 0}}},
        "root_meta": {"project_output_schema_version": 1},
        "config_hash": "a",
    }
    result = service._compatibility(two_row, two_row)
    assert not result["replicates"]
    assert not result["seed"]


def test_invalid_probability_and_second_active_job_are_rejected(
    woodhen_copy: tuple[Path, Path],
) -> None:
    source, workspace = woodhen_copy
    service = WorkbenchService(source, workspace)
    with pytest.raises(WorkbenchError, match="between 0 and 1"):
        service.create_fork(1.1)
    gate = threading.Event()
    first = service.jobs.start("first", lambda: gate.wait(2))
    with pytest.raises(WorkbenchError, match="already running"):
        service.jobs.start("second", lambda: object())
    gate.set()
    assert service.jobs.get(first.job_id).status in {"queued", "running", "completed"}


def test_job_progress_carries_project_and_replicate_state(
    woodhen_copy: tuple[Path, Path],
) -> None:
    source, workspace = woodhen_copy
    service = WorkbenchService(source, workspace)
    gate = threading.Event()

    def operation(progress) -> object:
        progress(ProgressEvent("project_scenario_start", current=1, total=5, scenario="no_mgmt"))
        progress(
            ProgressEvent(
                "simulation_replicate_done",
                current=7,
                total=10,
                replicate=7,
                scenario="no_mgmt",
                message="Replicate 7 complete",
            )
        )
        gate.wait(2)
        return object()

    job = service.jobs.start("progress test", operation, with_progress=True)
    seen: list[tuple[str, int, int]] = []
    for _ in range(100):
        state = service.jobs.get(job.job_id)
        seen.append((state.phase, state.current, state.total))
        if any("replicate 7" in phase for phase, _, _ in seen):
            gate.set()
        if state.status == "completed":
            break
        time.sleep(0.01)
    assert state.status == "completed"
    assert any(
        "no_mgmt" in phase and current == 7 and total == 10 for phase, current, total in seen
    )
    assert state.total == 10
    assert state.current == 10
    assert state.message == "Completed"


def test_final_risk_uses_non_degenerate_wilson_intervals(woodhen_copy: tuple[Path, Path]) -> None:
    source, workspace = woodhen_copy
    service = WorkbenchService(source, workspace)
    risk = [{"generation": 40, "canonical": 0.0, "fork": 1.0}]
    rows = service._final_risk(risk, 1000)
    assert rows[0]["interval_method"] == "95% Wilson Monte Carlo interval"
    assert rows[0]["monte_carlo_interval"][1] > 0.0
    assert rows[1]["monte_carlo_interval"][0] < 1.0
