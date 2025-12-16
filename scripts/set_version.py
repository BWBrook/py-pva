from __future__ import annotations

import re
import sys
from pathlib import Path


def _replace_one(*, text: str, pattern: str, replacement: str, path: Path) -> str:
    new_text, n = re.subn(pattern, replacement, text, count=1, flags=re.MULTILINE)
    if n != 1:
        raise SystemExit(f"{path}: expected to replace 1 occurrence, replaced {n}")
    return new_text


def _validate_version(version: str) -> None:
    if version.strip() != version or version == "":
        raise SystemExit("Version must be a non-empty string with no leading/trailing whitespace.")

    # Minimal guardrail for obvious mistakes; PEP 440 allows more, but this covers our policy.
    if not re.match(r"^\d+\.\d+\.\d+(\.dev\d+|rc\d+)?$", version):
        raise SystemExit(
            "Version must match MAJOR.MINOR.PATCH[.devN|rcN] "
            "(examples: 1.0.0rc1, 1.0.0, 0.3.0.dev2)."
        )


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: python scripts/set_version.py <version>", file=sys.stderr)
        return 2

    version = argv[1]
    _validate_version(version)

    pyproject = Path("pyproject.toml")
    version_py = Path("src/pypva/_version.py")

    pyproject_text = pyproject.read_text(encoding="utf-8")
    version_py_text = version_py.read_text(encoding="utf-8")

    pyproject_text = _replace_one(
        text=pyproject_text,
        pattern=r'^version\s*=\s*"[^"]+"\s*$',
        replacement=f'version = "{version}"',
        path=pyproject,
    )
    version_py_text = _replace_one(
        text=version_py_text,
        pattern=r'^__version__\s*=\s*"[^"]+"\s*$',
        replacement=f'__version__ = "{version}"',
        path=version_py,
    )

    pyproject.write_text(pyproject_text, encoding="utf-8")
    version_py.write_text(version_py_text, encoding="utf-8")

    print(f"Set version to {version} in {pyproject} and {version_py}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
