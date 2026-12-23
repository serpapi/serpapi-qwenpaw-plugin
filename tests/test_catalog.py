from __future__ import annotations

import json

from serpapi_qwenpaw_plugin import engine_catalog


def test_bundled_catalog_matches_its_manifest() -> None:
    # Fails when an engine file was edited, added, or removed by hand.
    # Run build-engines.py to regenerate the catalog and its manifest together.
    assert engine_catalog.catalog_generated_at(engine_catalog.ENGINES_DIR) is not None


def test_bundled_catalog_is_complete() -> None:
    files = sorted(engine_catalog.ENGINES_DIR.glob("*.json"))
    names = {path.stem for path in files}

    assert len(files) >= engine_catalog.MIN_ENGINES
    assert engine_catalog.REQUIRED_ENGINES | {"extract"} <= names
    for path in files:
        schema = json.loads(path.read_text(encoding="utf-8"))
        assert schema["engine"] == path.stem
        assert schema["params"]
