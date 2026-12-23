"""Assemble the browser page: copy `web/` and pack the engine source beside it.

uv run python scripts/build_web.py            # writes dist_web/
python -m http.server 8931 -d dist_web        # then open http://localhost:8931
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Not needed in a browser, and not importable there.
SKIP = {"workbench", "desktop.py", "desktop_runner.py"}


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    package = ROOT / "src" / "pypva"
    sources = {
        f"pypva/{path.relative_to(package).as_posix()}": path.read_text(encoding="utf-8")
        for path in sorted(package.rglob("*.py"))
        if path.relative_to(package).parts[0] not in SKIP
    }
    configs = {
        path.stem: path.read_text(encoding="utf-8")
        for path in sorted((ROOT / "studies" / "woodhen" / "configs").glob("*.yaml"))
    }
    payload = {"sources": sources, "configs": configs}
    (out / "engine.json").write_text(json.dumps(payload), encoding="utf-8")
    for path in sorted((ROOT / "web").iterdir()):
        shutil.copyfile(path, out / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist_web")
    build(parser.parse_args().out)
