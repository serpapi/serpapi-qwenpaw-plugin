from __future__ import annotations

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_plugin_json_and_pyproject_agree() -> None:
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    assert manifest["version"] == project["version"]
    assert manifest["dependencies"] == project["dependencies"]
    assert manifest["license"] == project["license"]


def test_qwenpaw_version_range_is_accepted_by_the_plugin_market() -> None:
    # The Plugin Market rejects a package unless the major version of
    # qwenpaw_version.max is 1 or 2. QwenPaw reads the range as >=min, <max.
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    supported = manifest["qwenpaw_version"]
    minimum = tuple(int(part) for part in supported["min"].split("."))
    maximum = tuple(int(part) for part in supported["max"].split("."))

    assert maximum[0] in (1, 2)
    assert minimum < maximum


def test_the_plugin_declares_what_it_registers() -> None:
    # The plugin registers its tools, and a hook that restarts the per-request
    # search count (SERPAPI_MAX_SEARCHES_PER_REQUEST).
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))

    assert manifest["sdk"]["capabilities"] == ["tools", "hooks"]
