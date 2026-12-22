from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

import pypva
from pypva.study import MANIFEST_NAME, StudyBundle, StudyError


def _bundle_tree(tmp_path: Path) -> Path:
    root = tmp_path / "study"
    (root / "configs").mkdir(parents=True)
    (root / "configs" / "toy.yaml").write_text(
        (Path(__file__).parent / "fixtures" / "configs" / "schema_v11.yaml").read_text(),
        encoding="utf-8",
    )
    (root / "project.yaml").write_text(
        """project_schema_version: 1
name: toy
description: null
scenarios: [{id: toy, config: configs/toy.yaml}]
compare: {enabled: false, scenarios: null, seed: null, independent_seeds: false}
sweeps: []
gsa: []
execution: {workers: 1}
reporting: {build_html: false, build_pdf: false, no_plots: true}
""",
        encoding="utf-8",
    )
    return root


def test_bundle_hash_coverage_tamper_and_relocation(tmp_path: Path) -> None:
    root = _bundle_tree(tmp_path)
    bundle = StudyBundle.create(root, study_id="toy", project="project.yaml")
    loaded = StudyBundle.load(root)
    assert loaded.revision_id == bundle.revision_id
    relocated = tmp_path / "relocated"
    shutil.copytree(root, relocated)
    assert StudyBundle.load(relocated).revision_id == bundle.revision_id
    (relocated / "configs" / "toy.yaml").write_text("tampered\n", encoding="utf-8")
    with pytest.raises(StudyError, match="tamper"):
        StudyBundle.load(relocated)
    (root / "extra.txt").write_text("not declared", encoding="utf-8")
    with pytest.raises(StudyError, match="coverage"):
        StudyBundle.load(root)


@pytest.mark.parametrize("raw", ["/tmp/project.yaml", "../project.yaml", "configs/../x.yaml"])
def test_manifest_rejects_absolute_and_traversal(tmp_path: Path, raw: str) -> None:
    root = _bundle_tree(tmp_path)
    StudyBundle.create(root, study_id="toy", project="project.yaml")
    manifest = json.loads((root / MANIFEST_NAME).read_text())
    manifest["project"] = raw
    (root / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(StudyError):
        StudyBundle.load(root)


def test_locked_fork_records_exact_parent(tmp_path: Path) -> None:
    locked = StudyBundle.create(_bundle_tree(tmp_path), study_id="toy", project="project.yaml")
    forked = locked.fork(tmp_path / "fork")
    assert forked.state == "working"
    assert forked.revision.parent_revision == locked.revision_id
    assert forked.revision.metadata["forked_from"] == locked.revision_id
    with pytest.raises(StudyError):
        forked.fork(tmp_path / "fork2")


def test_study_run_metadata_is_bound(tmp_path: Path) -> None:
    bundle = StudyBundle.create(_bundle_tree(tmp_path), study_id="toy", project="project.yaml")
    out = bundle.run(tmp_path / "out", seed=123, overwrite=False)
    metadata = json.loads((out / "project_metadata.json").read_text())
    assert metadata["study_id"] == "toy"
    assert metadata["study_revision"] == bundle.revision_id
    run_metadata = json.loads((out / "scenarios" / "toy" / "run_metadata.json").read_text())
    assert run_metadata["study_revision"] == bundle.revision_id
    assert run_metadata["study_lineage"] == [bundle.revision_id]


def test_external_dependency_traversal_is_rejected(tmp_path: Path) -> None:
    root = _bundle_tree(tmp_path)
    outside = tmp_path / "outside.yaml"
    outside.write_text((root / "configs" / "toy.yaml").read_text(), encoding="utf-8")
    (root / "project.yaml").write_text(
        (root / "project.yaml").read_text().replace("configs/toy.yaml", "../outside.yaml"),
        encoding="utf-8",
    )
    with pytest.raises(StudyError, match="project dependency"):
        StudyBundle.create(root, study_id="toy", project="project.yaml")


def test_external_symlink_and_nested_manifest_rules(tmp_path: Path) -> None:
    root = _bundle_tree(tmp_path)
    outside = tmp_path / "outside.yaml"
    outside.write_text("external", encoding="utf-8")
    (root / "configs" / "linked.yaml").symlink_to(outside)
    with pytest.raises(StudyError, match="Symlinked"):
        StudyBundle.create(root, study_id="toy", project="project.yaml")

    linked = root / "configs" / "linked.yaml"
    linked.unlink()
    nested = root / "nested"
    nested.mkdir()
    (nested / MANIFEST_NAME).write_text("declared nested manifest", encoding="utf-8")
    bundle = StudyBundle.create(root, study_id="toy", project="project.yaml")
    assert "nested/study_manifest.json" in bundle.revision.files


def test_output_inside_source_and_locked_reseal_are_rejected(tmp_path: Path) -> None:
    root = _bundle_tree(tmp_path)
    bundle = StudyBundle.create(root, study_id="toy", project="project.yaml")
    with pytest.raises(StudyError, match="output directory"):
        bundle.run(root / "outputs")
    with pytest.raises(StudyError, match="reseal"):
        StudyBundle.create(root, study_id="toy", project="project.yaml")
    with pytest.raises(StudyError, match="source bundle"):
        bundle.fork(root / "nested-fork")


def test_edit_refresh_preserves_parent_and_rebinds_cached_run(tmp_path: Path) -> None:
    locked = StudyBundle.create(_bundle_tree(tmp_path), study_id="toy", project="project.yaml")
    out = tmp_path / "shared-out"
    locked.run(out, seed=123)
    forked = locked.fork(tmp_path / "fork")
    config = forked.root / "configs" / "toy.yaml"
    config.write_text(config.read_text() + "\n# edited working study\n", encoding="utf-8")
    refreshed = StudyBundle.load(forked.root, verify=False).refresh()
    assert refreshed.revision_id != locked.revision_id
    assert refreshed.revision.parent_revision == locked.revision_id
    refreshed.run(out, seed=123, overwrite=True)
    root_meta = json.loads((out / "project_metadata.json").read_text())
    run_meta = json.loads((out / "scenarios" / "toy" / "run_metadata.json").read_text())
    assert root_meta["study_revision"] == refreshed.revision_id
    assert run_meta["study_revision"] == refreshed.revision_id
    assert run_meta["study_lineage"] == [locked.revision_id, refreshed.revision_id]


def test_woodhen_bundle_contract() -> None:
    root = Path(__file__).parents[1] / "studies" / "woodhen"
    bundle = StudyBundle.load(root)
    assert bundle.revision.status == "provisional"
    assert bundle.revision.metadata["source_inventory"].endswith("source_parameter_inventory.yaml")
    project = yaml.safe_load((root / "project.yaml").read_text())
    expected = {
        "no_mgmt": (40, 20),
        "pig_control": (40, 140),
        "captive_pig": (40, 140),
        "rodent_eradication": (5, 650),
        "future_baseline": (75, 650),
    }
    assert [s["id"] for s in project["scenarios"]] == list(expected)
    for scenario in project["scenarios"]:
        cfg = yaml.safe_load((root / scenario["config"]).read_text())
        assert cfg["simulation"]["replicates"] == 1000
        assert cfg["simulation"]["time_steps"] == expected[scenario["id"]][0]
        assert cfg["simulation"]["seed"] == 8727
        assert cfg["simulation"]["quasi_extinction"]["total"] == 0
        assert cfg["model"]["population"]["carrying_capacity"] == expected[scenario["id"]][1]
    captive = yaml.safe_load((root / "configs/03_captive_pig.yaml").read_text())
    removals = [a for a in captive["model"]["actions"] if a["kind"] == "harvest"]
    assert len(removals) == 8
    assert {(a["at_time_step"], a["sex"], tuple(a["classes"]), a["quota"]) for a in removals} == {
        (2, "female", (1,), 1),
        (2, "male", (1,), 1),
        (2, "female", (2,), 1),
        (2, "male", (2,), 1),
        (3, "female", (1,), 1),
        (3, "male", (1,), 1),
        (3, "female", (2,), 1),
        (3, "male", (2,), 1),
    }
    crosswalk = yaml.safe_load((root / "provenance/assumption_crosswalk.yaml").read_text())
    topics = {item["topic"]: item["status"] for item in crosswalk["items"]}
    for topic in [
        "recruitment",
        "lethal_equivalents",
        "environmental_draws",
        "intervention_timing",
        "state_count_interpretation",
        "pair_K_units",
        "stage_plus_group",
    ]:
        assert topic in topics
    assert topics["environmental_draws"] == "approximate"
    assert topics["intervention_timing"] == "mapped"
    count_item = next(
        item for item in crosswalk["items"] if item["topic"] == "intervention_count_ambiguity"
    )
    assert "availability-limited" in count_item["note"]
    assert "intervention outputs" in count_item["note"]
    inventory = yaml.safe_load((root / "provenance/source_parameter_inventory.yaml").read_text())
    for key in [
        "stasis",
        "sex_ratio_init",
        "monogamy",
        "K_sd",
        "B_on_fec",
        "purge_kappa",
        "cat_freq",
        "cat_surv",
        "cat_repro",
    ]:
        assert key in inventory["baseline"]


def test_woodhen_scenarios_reproduce_the_historical_ordering() -> None:
    """Unmanaged birds usually die out; captive breeding plus pig control succeeds."""
    root = Path(__file__).parents[1] / "studies" / "woodhen"
    reference = yaml.safe_load((root / "provenance/rpva_reference.yaml").read_text())
    risk: dict[str, float] = {}
    for scenario in ("no_mgmt", "pig_control", "captive_pig"):
        config = next(root.glob(f"configs/*_{scenario}.yaml"))
        raw = yaml.safe_load(config.read_text())
        raw["simulation"]["replicates"] = 150
        result = pypva.run(pypva.config.from_dict(raw))
        ends = [int(t["female"].iloc[-1]) for t in result.trajectories]
        risk[scenario] = sum(n == 0 for n in ends) / len(ends)
        # Five binomial standard errors at 150 replicates is about 0.2 at most.
        assert abs(risk[scenario] - reference["py_pva"]["study"][scenario][0]) < 0.2
    assert risk["no_mgmt"] > risk["pig_control"] > risk["captive_pig"]
    assert risk["captive_pig"] < 0.1
