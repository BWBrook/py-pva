from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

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
