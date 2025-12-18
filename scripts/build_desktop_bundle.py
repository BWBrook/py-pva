from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True, slots=True)
class BuildTarget:
    name: str
    entry_script: Path
    windowed: bool


def _run(cmd: list[str], *, cwd: Path | None = None) -> None:
    display = " ".join(str(x) for x in cmd)
    print(f"$ {display}")
    subprocess.run(cmd, cwd=str(cwd) if cwd is not None else None, check=True)


def _git_sha() -> str:
    try:
        out = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
        return out or "nogit"
    except Exception:
        return "nogit"


def _version() -> str:
    try:
        import pypva

        return str(pypva.__version__)
    except Exception:  # pragma: no cover
        return "0.0.0"


def _platform_tag() -> str:
    sys_name = platform.system().lower()
    arch = platform.machine().lower() or "unknown"
    if sys_name.startswith("darwin"):
        sys_name = "macos"
    return f"{sys_name}-{arch}"


def _ensure_empty_dir(path: Path, *, overwrite: bool) -> None:
    if path.exists():
        if not overwrite:
            raise SystemExit(f"Refusing to overwrite existing folder (use --overwrite): {path}")
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def _zip_dir(src_dir: Path, *, zip_path: Path) -> None:
    if zip_path.exists():
        zip_path.unlink()
    base = zip_path.with_suffix("")
    if base.exists():
        shutil.rmtree(base)
    shutil.copytree(src_dir, base)
    shutil.make_archive(str(base), "zip", root_dir=str(base))
    shutil.rmtree(base)


def build_bundle(*, out_dir: Path, overwrite: bool) -> Path:
    out_dir = out_dir.resolve()
    _ensure_empty_dir(out_dir, overwrite=overwrite)

    version = _version()
    sha = _git_sha()
    date = datetime.now(tz=UTC).strftime("%Y-%m-%d")
    plat = _platform_tag()

    repo_root = Path(__file__).resolve().parents[1]
    entry_dir = repo_root / "scripts" / "pyinstaller"
    targets = [
        BuildTarget(name="pva", entry_script=entry_dir / "entry_pva.py", windowed=False),
        BuildTarget(
            name="pva-desktop",
            entry_script=entry_dir / "entry_pva_desktop.py",
            windowed=True,
        ),
    ]

    build_dir = out_dir / "pyinstaller_build"
    dist_dir = out_dir / "pyinstaller_dist"
    spec_dir = out_dir / "pyinstaller_spec"
    build_dir.mkdir(parents=True, exist_ok=True)
    dist_dir.mkdir(parents=True, exist_ok=True)
    spec_dir.mkdir(parents=True, exist_ok=True)

    # Build each target into its own onedir folder.
    for t in targets:
        if not t.entry_script.exists():
            raise SystemExit(f"Missing entry script: {t.entry_script}")

        cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onedir",
            "--name",
            t.name,
            "--distpath",
            str(dist_dir),
            "--workpath",
            str(build_dir),
            "--specpath",
            str(spec_dir),
            # Ensure the Tk matplotlib backend is available for plot generation.
            "--hidden-import",
            "matplotlib.backends.backend_tkagg",
            "--hidden-import",
            "matplotlib.backends._backend_tk",
            # Collect matplotlib data files (fonts, styles) without bundling its test suite.
            "--collect-data",
            "matplotlib",
            str(t.entry_script),
        ]
        if t.windowed:
            cmd.insert(4, "--windowed")
        _run(cmd, cwd=repo_root)

    bundle_dir = out_dir / "bundle"
    bundle_dir.mkdir(parents=True, exist_ok=True)

    # Copy outputs into a single shareable folder.
    for t in targets:
        built = dist_dir / t.name
        if platform.system().lower().startswith("darwin") and t.windowed:
            # On macOS windowed apps are produced as .app bundles.
            built = dist_dir / f"{t.name}.app"
        if not built.exists():
            raise SystemExit(f"PyInstaller output not found: {built}")
        shutil.copytree(built, bundle_dir / built.name)

    meta = {
        "desktop_bundle_schema_version": 1,
        "version": version,
        "git_sha": sha,
        "platform": plat,
        "built_at_utc": datetime.now(tz=UTC).isoformat(),
        "targets": [{"name": t.name, "windowed": t.windowed} for t in targets],
    }
    (out_dir / "bundle_metadata.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    zip_name = f"py-pva_desktop_{plat}_v{version}_g{sha}_{date}.zip"
    zip_path = out_dir / zip_name
    _zip_dir(bundle_dir, zip_path=zip_path)
    return zip_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a shareable desktop+CLI bundle using PyInstaller."
    )
    parser.add_argument("--out", required=True, help="Output directory under artefacts/.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite output folder.")
    args = parser.parse_args()

    out_dir = Path(args.out)
    zip_path = build_bundle(out_dir=out_dir, overwrite=bool(args.overwrite))
    print(f"Wrote: {zip_path}")


if __name__ == "__main__":
    main()
