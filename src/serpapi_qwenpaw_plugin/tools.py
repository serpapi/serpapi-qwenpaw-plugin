"""SerpApi search, extract, and engine catalog tools.

The tools follow the serpapi-mcp `search` and `extract` tools and its engine
resources. This module has no QwenPaw imports; `plugin.py` registers it.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import engine_catalog
from .client import MISSING_API_KEY, SerpApiError, call_serpapi
from .limits import SearchLimit
from .search_input import search_input_error

logger = logging.getLogger(__name__)

DEFAULT_ENGINE = "google_light"
COMPACT_REMOVED_FIELDS = (
    "search_metadata",
    "search_parameters",
    "search_information",
    "pagination",
    "serpapi_pagination",
)


@dataclass(frozen=True)
class TextResult:
    """Tool output: JSON or Markdown text, or an error message."""

    content: str
    is_error: bool = False


def search(
    params: dict[str, Any] | None = None,
    mode: str = "complete",
    *,
    api_key: str,
    limit: SearchLimit | None = None,
) -> TextResult:
    """Search any SerpApi engine with any of its parameters.

    `limit` counts the request once it is certain to be sent, so a call the
    checks below turn away does not use up the user's search limit.
    """
    if mode not in ("complete", "compact"):
        return TextResult("Error: Invalid mode. Must be 'complete' or 'compact'", is_error=True)

    params = dict(params or {})
    output = params.get("output", "json")
    if output not in ("json", "md"):
        return TextResult(
            "Error: Invalid output. Use either 'md' or 'json' for the output parameter.",
            is_error=True,
        )
    if params.get("engine") in (None, ""):
        params["engine"] = DEFAULT_ENGINE

    error = search_input_error(params)
    if error:
        return TextResult(error, is_error=True)

    if limit is not None:
        if not api_key:
            return TextResult(f"Error: {MISSING_API_KEY}", is_error=True)
        refusal = limit.admit(params)
        if refusal:
            return TextResult(refusal, is_error=True)

    try:
        response = call_serpapi(params["engine"], {**params, "output": output}, api_key=api_key)
    except SerpApiError as exc:
        return TextResult(f"Error: {exc}", is_error=True)
    except Exception as exc:  # noqa: BLE001 - report any failure to the agent, as MCP does
        logger.warning("SerpApi search failed (%s)", type(exc).__name__)
        message = str(exc).replace(api_key, "[redacted]") if api_key else str(exc)
        return TextResult(f"Error: {message[:500]}", is_error=True)

    if isinstance(response, str):
        return TextResult(response)
    if mode == "compact":
        for field in COMPACT_REMOVED_FIELDS:
            response.pop(field, None)
    return TextResult(json.dumps(response, indent=2, ensure_ascii=False))


def extract(
    params: dict[str, Any] | None = None,
    mode: str = "complete",
    *,
    api_key: str,
    limit: SearchLimit | None = None,
) -> TextResult:
    """Extract a page, map a site's URLs, or crawl a site with the Extract API."""
    params = {**(params or {}), "engine": "extract"}
    if mode == "compact":
        params.setdefault("output", "md")
    result = search(params, mode, api_key=api_key, limit=limit)
    if (
        mode == "compact"
        and params.get("mode", "scrape") == "scrape"
        and params.get("output", "json") == "json"
        and str(params.get("include_markdown", True)).lower() != "false"
        and "json_restrictor" not in params
        and not result.is_error
    ):
        data = json.loads(result.content)
        if "markdown" in data:
            return TextResult(
                json.dumps(
                    {key: data[key] for key in ("markdown", "error") if key in data},
                    indent=2,
                    ensure_ascii=False,
                )
            )
    return result


def _engine_files() -> list[Path]:
    if not engine_catalog.ENGINES_DIR.exists():
        logger.warning("Engines directory not found: %s", engine_catalog.ENGINES_DIR)
        return []
    return sorted(engine_catalog.ENGINES_DIR.glob("*.json"))


def engines(engine: str | None = None) -> TextResult:
    """List the SerpApi engines, or describe one engine's parameters."""
    if engine is None or engine == "":
        names = [path.stem for path in _engine_files()]
        return TextResult(
            json.dumps(
                {
                    "count": len(names),
                    "engines": names,
                    "schema": {
                        "note": (
                            "Call serpapi_engines with an engine for its flat schema: "
                            "params are engine-specific; common_params are shared "
                            "SerpApi parameters."
                        ),
                        "params_key": "params",
                        "common_params_key": "common_params",
                    },
                }
            )
        )
    if not isinstance(engine, str) or not re.fullmatch(r"[a-z0-9_]+", engine):
        return TextResult(
            f"Error: Invalid engine name: {engine!r}. Expected [a-z0-9_]+.", is_error=True
        )
    path = engine_catalog.ENGINES_DIR / f"{engine}.json"
    try:
        known = path.is_file()
    except OSError:  # for example, a name too long to be a file name
        known = False
    if not known:
        return TextResult(
            f"Error: Unknown engine: {engine!r}. "
            "Call serpapi_engines without an engine for the full list.",
            is_error=True,
        )
    schema = json.loads(path.read_text(encoding="utf-8"))
    schema.get("common_params", {}).pop("api_key", None)
    # Single-line JSON keeps the agent's context compact.
    return TextResult(json.dumps(schema))
