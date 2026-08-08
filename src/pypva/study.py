"""Strict-v1, relocatable study bundles.

Study bundles are immutable, content-addressed inputs.  ``PVAProject`` remains
the execution recipe; this module supplies the auditable identity and lineage
around that recipe.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from .project import ProjectConfigError, ProjectRunError, load_project, run_project

STUDY_SCHEMA_VERSION = 1
MANIFEST_NAME = "study_manifest.json"


class StudyError(ValueError):
    """Raised when a study bundle is invalid or tampered with."""


def _canonical(payload: object) -> bytes:
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return (text + "\n").encode()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_rel(raw: str, *, context: str = "path") -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise StudyError(f"{context} must be a non-empty relative path")
    p = PurePosixPath(raw)
    if "\\" in raw or p.is_absolute() or raw.startswith(("/", "\\")) or ":" in p.parts[0]:
        raise StudyError(f"{context} must be relative: {raw!r}")
    if any(part in {"", ".", ".."} for part in p.parts):
        raise StudyError(f"{context} contains traversal or empty components: {raw!r}")
    return p.as_posix()


@dataclass(frozen=True, slots=True)
class StudyRevision:
    study_id: str
    revision_id: str
    state: str
    parent_revision: str | None
    project: str
    status: str
    files: dict[str, str]
    metadata: dict[str, Any]

    def to_manifest(self) -> dict[str, Any]:
        return {
            "study_schema_version": STUDY_SCHEMA_VERSION,
            "study_id": self.study_id,
            "revision_id": self.revision_id,
            "state": self.state,
            "parent_revision": self.parent_revision,
            "project": self.project,
            "status": self.status,
            "files": dict(sorted(self.files.items())),
            "metadata": self.metadata,
        }


def _revision_id(payload: dict[str, Any]) -> str:
    unsigned = dict(payload)
    unsigned.pop("revision_id", None)
    return hashlib.sha256(_canonical(unsigned)).hexdigest()


class StudyBundle:
    """A strict-v1 study directory with a signed-by-content manifest."""

    def __init__(self, root: Path, revision: StudyRevision):
        self.root = root.resolve()
        self.revision = revision

    @property
    def study_id(self) -> str:
        return self.revision.study_id

    @property
    def revision_id(self) -> str:
        return self.revision.revision_id

    @property
    def state(self) -> str:
        return self.revision.state

    @property
    def project_path(self) -> Path:
        return self.root / self.revision.project

    @classmethod
    def load(cls, path: str | Path, *, verify: bool = True) -> StudyBundle:
        root = Path(path).resolve()
        if not root.is_dir():
            raise StudyError(f"Study bundle is not a directory: {root}")
        manifest_path = root / MANIFEST_NAME
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise StudyError(f"Could not read {MANIFEST_NAME}: {root}") from exc
        if not isinstance(raw, dict):
            raise StudyError("Study manifest must be a JSON object")
        allowed = {
            "study_schema_version",
            "study_id",
            "revision_id",
            "state",
            "parent_revision",
            "project",
            "status",
            "files",
            "metadata",
        }
        unknown = set(raw) - allowed
        if unknown:
            raise StudyError(f"Study manifest has unknown keys: {', '.join(sorted(unknown))}")
        if int(raw.get("study_schema_version", 0)) != STUDY_SCHEMA_VERSION:
            raise StudyError("Unsupported study_schema_version")
        study_id = str(raw.get("study_id", ""))
        if not study_id or any(ch in study_id for ch in "/\\"):
            raise StudyError("study_id must be a non-empty simple identifier")
        state = str(raw.get("state", ""))
        if state not in {"locked", "working"}:
            raise StudyError("state must be locked or working")
        project = _safe_rel(str(raw.get("project", "")), context="project")
        files_raw = raw.get("files")
        if not isinstance(files_raw, dict) or not files_raw:
            raise StudyError("files must be a non-empty mapping")
        files: dict[str, str] = {}
        for key, value in files_raw.items():
            rel = _safe_rel(str(key), context="files path")
            digest = str(value)
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise StudyError(f"Invalid sha256 for declared file {rel!r}")
            files[rel] = digest
        if project not in files:
            raise StudyError("project must be included in declared files")
        metadata = raw.get("metadata", {})
        if not isinstance(metadata, dict):
            raise StudyError("metadata must be a mapping")
        revision = StudyRevision(
            study_id=study_id,
            revision_id=str(raw.get("revision_id", "")),
            state=state,
            parent_revision=(
                str(raw["parent_revision"]) if raw.get("parent_revision") is not None else None
            ),
            project=project,
            status=str(raw.get("status", "provisional")),
            files=files,
            metadata=dict(metadata),
        )
        if revision.revision_id != _revision_id(revision.to_manifest()):
            raise StudyError("Study revision_id does not match manifest content")
        bundle = cls(root, revision)
        if verify:
            bundle.verify()
        return bundle

    @classmethod
    def create(
        cls,
        root: str | Path,
        *,
        study_id: str,
        project: str,
        state: str = "locked",
        parent_revision: str | None = None,
        status: str = "provisional",
        metadata: dict[str, Any] | None = None,
    ) -> StudyBundle:
        """Create a manifest for an already-populated bundle directory."""
        bundle_root = Path(root).resolve()
        if not bundle_root.is_dir():
            raise StudyError(f"Study bundle is not a directory: {bundle_root}")
        _safe_rel(project, context="project")
        if state not in {"locked", "working"}:
            raise StudyError("state must be locked or working")
        files: dict[str, str] = {}
        for path in sorted(bundle_root.rglob("*")):
            if not path.is_file() or path.name == MANIFEST_NAME:
                continue
            rel = path.relative_to(bundle_root).as_posix()
            files[_safe_rel(rel, context="file path")] = _sha256(path)
        if project not in files:
            raise StudyError(f"project file is missing: {project}")
        revision = StudyRevision(
            study_id=study_id,
            revision_id="",
            state=state,
            parent_revision=parent_revision,
            project=project,
            status=status,
            files=files,
            metadata=dict(metadata or {}),
        )
        revision = dataclasses.replace(revision, revision_id=_revision_id(revision.to_manifest()))
        (bundle_root / MANIFEST_NAME).write_bytes(_canonical(revision.to_manifest()))
        return cls.load(bundle_root)

    def verify(self) -> None:
        declared = set(self.revision.files)
        actual = {
            p.relative_to(self.root).as_posix()
            for p in self.root.rglob("*")
            if p.is_file() and p.name != MANIFEST_NAME
        }
        if actual != declared:
            missing = sorted(declared - actual)
            extra = sorted(actual - declared)
            raise StudyError(f"Declared-file coverage mismatch (missing={missing}, extra={extra})")
        for rel, expected in self.revision.files.items():
            if _sha256(self.root / rel) != expected:
                raise StudyError(f"Study bundle tamper detected: {rel}")
        if self.revision.revision_id != _revision_id(self.revision.to_manifest()):
            raise StudyError("Study revision hash no longer matches manifest")

    def fork(self, destination: str | Path, *, study_id: str | None = None) -> StudyBundle:
        """Copy this revision into an explicitly derivative working study."""
        self.verify()
        if self.state != "locked":
            raise StudyError("Only a locked revision can be forked")
        dest = Path(destination).resolve()
        if dest.exists():
            raise StudyError(f"Fork destination already exists: {dest}")
        shutil.copytree(self.root, dest)
        return self.create(
            dest,
            study_id=study_id or self.study_id,
            project=self.revision.project,
            state="working",
            parent_revision=self.revision_id,
            status=self.revision.status,
            metadata={**self.revision.metadata, "forked_from": self.revision_id},
        )

    def run(
        self,
        out_dir: str | Path,
        *,
        seed: int | None = None,
        workers: int | None = None,
        overwrite: bool = False,
    ) -> Path:
        """Run the bundle's project while binding study identity into outputs."""
        self.verify()
        try:
            project = load_project(self.project_path)
            return run_project(
                project,
                out_dir,
                overwrite=overwrite,
                seed=seed,
                workers=workers,
                study_metadata={
                    "study_id": self.study_id,
                    "study_revision": self.revision_id,
                    "study_parent_revision": self.revision.parent_revision,
                    "study_status": self.revision.status,
                    "study_lineage": [
                        x
                        for x in [self.revision.parent_revision, self.revision_id]
                        if x is not None
                    ],
                },
            )
        except (ProjectConfigError, ProjectRunError) as exc:
            raise StudyError(str(exc)) from exc


def load_study(path: str | Path) -> StudyBundle:
    return StudyBundle.load(path)


__all__ = [
    "MANIFEST_NAME",
    "STUDY_SCHEMA_VERSION",
    "StudyBundle",
    "StudyError",
    "StudyRevision",
    "load_study",
]
