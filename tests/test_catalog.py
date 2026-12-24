from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from serpapi_qwenpaw_plugin import engine_catalog, schemas

ROOT = Path(__file__).resolve().parents[1]

# The generator is development tooling outside the package, so load it by path.
_spec = importlib.util.spec_from_file_location("build_engines", ROOT / "build-engines.py")
build_engines = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_engines)


def test_bundled_catalog_matches_its_manifest() -> None:
    # Fails when an engine file was edited, added, or removed by hand.
    # Run build-engines.py to regenerate the catalog and its manifest together.
    assert build_engines.catalog_generated_at(engine_catalog.ENGINES_DIR) is not None


def test_bundled_catalog_is_complete() -> None:
    files = sorted(engine_catalog.ENGINES_DIR.glob("*.json"))
    names = {path.stem for path in files}

    assert len(files) >= build_engines.MIN_ENGINES
    assert build_engines.REQUIRED_ENGINES | {"extract"} <= names
    for path in files:
        schema = json.loads(path.read_text(encoding="utf-8"))
        assert schema["engine"] == path.stem
        assert schema["params"]


def test_schemas_list_serpapi_defaults_but_always_require_an_engine() -> None:
    # SerpApi's own default engine is google, but the search tool uses
    # google_light, so every schema requires `engine` and gives it no default.
    with_defaults = 0
    for path in sorted(engine_catalog.ENGINES_DIR.glob("*.json")):
        schema = json.loads(path.read_text(encoding="utf-8"))
        engine = schema["common_params"]["engine"]
        assert engine.get("required") is True, path.stem
        assert "default" not in engine, path.stem
        assert "(default)" not in engine.get("description", ""), path.stem
        with_defaults += any(
            "default" in value
            for group in ("params", "common_params")
            for value in schema[group].values()
        )

    assert with_defaults >= build_engines.MIN_ENGINES


def test_engines_named_in_the_search_description_exist() -> None:
    # A model copies these names, and an unknown engine costs it a failed call.
    listed = schemas.SEARCH_DESCRIPTION.split("Supported engines include (not limited to):")[1]
    names = re.findall(r"^\s+- ([a-z0-9_]+)$", listed, flags=re.MULTILINE)

    assert len(names) >= 10
    known = {path.stem for path in engine_catalog.ENGINES_DIR.glob("*.json")}
    assert not set(names) - known


def test_catalog_reads_do_not_depend_on_the_locale() -> None:
    # Some engine files hold non-ASCII text. Windows with a non-UTF-8 code page
    # fails on a read that names no encoding; an ASCII locale does the same here.
    assert any(
        any(byte > 127 for byte in path.read_bytes())
        for path in engine_catalog.ENGINES_DIR.glob("*.json")
    )
    code = (
        "from serpapi_qwenpaw_plugin import engine_catalog, engine_input_rules, tools\n"
        "for path in sorted(engine_catalog.ENGINES_DIR.glob('*.json')):\n"
        "    engine_input_rules.get_search_input_spec({'engine': path.stem})\n"
        "    assert not tools.engines(path.stem).is_error, path.stem\n"
    )
    env = {
        **os.environ,
        "LC_ALL": "C",
        "LANG": "C",
        "PYTHONUTF8": "0",
        "PYTHONCOERCECLOCALE": "0",
    }

    done = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120
    )

    assert done.returncode == 0, done.stderr[-800:]
