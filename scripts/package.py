"""Build the plugin ZIP for GitHub Releases and the QwenPaw Plugin Market.

Usage: python scripts/package.py
Writes dist/serpapi-qwenpaw-plugin-<version>.zip with only the files QwenPaw
loads. The same files always give the same ZIP, so its hash is reproducible.
"""

from __future__ import annotations

import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "serpapi-qwenpaw-plugin"
RUNTIME_PATHS = (
    "plugin.json",
    "main.py",
    "README.md",
    "README_zh.md",
    "LICENSE",
    "src/serpapi_qwenpaw_plugin",
)
MAX_BYTES = 10 * 1024 * 1024  # the Plugin Market's upload limit


def runtime_files() -> list[Path]:
    """Return the files QwenPaw needs, relative to the repository root."""
    files: list[Path] = []
    for name in RUNTIME_PATHS:
        path = ROOT / name
        candidates = sorted(path.rglob("*")) if path.is_dir() else [path]
        files.extend(
            candidate.relative_to(ROOT)
            for candidate in candidates
            if candidate.is_file()
            and "__pycache__" not in candidate.parts
            and candidate.suffix != ".pyc"
            and not candidate.name.endswith(".lock")
            # Hidden files, such as the catalog manifest, are not read at run time.
            and not candidate.name.startswith(".")
        )
    return files


def stage(target: Path) -> Path:
    """Copy the runtime files into ``target``, as QwenPaw installs them."""
    for relative in runtime_files():
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)
    return target


def build(dist: Path = ROOT / "dist") -> Path:
    version = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
    target = dist / f"{NAME}-{version}.zip"
    dist.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for relative in runtime_files():
            entry = zipfile.ZipInfo(
                f"{NAME}/{relative.as_posix()}", date_time=(1980, 1, 1, 0, 0, 0)
            )
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, (ROOT / relative).read_bytes())
    size = target.stat().st_size
    if size > MAX_BYTES:
        sys.exit(f"{target.name} is {size:,} bytes, over the Plugin Market's 10 MB limit.")
    return target


if __name__ == "__main__":
    built = build()
    print(f"{built.relative_to(ROOT)} ({built.stat().st_size:,} bytes)")
