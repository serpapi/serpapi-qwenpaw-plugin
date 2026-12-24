"""Check engine parameters before running a SerpApi search.

This follows the guided search in serpapi-mcp. QwenPaw tools cannot ask the
user for input mid-call, so a missing parameter returns the same error that
the MCP server returns to clients without elicitation.
"""

from __future__ import annotations

from typing import Any

from .engine_input_rules import get_search_input_spec


def search_input_error(params: dict[str, Any]) -> str | None:
    """Return an error naming invalid or missing engine parameters, if any."""
    try:
        spec = get_search_input_spec(params)
    except OSError:
        # An engine name too long to be a file name is not in the catalog.
        # SerpApi answers it like any other unknown engine.
        spec = None
    if spec is None:
        return None
    error = spec.validation_error(params)
    if error:
        return f"Error: {error}"
    missing = spec.missing_fields(params)
    if not missing:
        return None
    label = spec.engine.replace("_", " ").title()
    return (
        f"Error: Missing {label} parameters: {', '.join(missing)}. "
        "Ask for these values and retry. "
        f'See serpapi_engines with {{"engine": "{spec.engine}"}}.'
    )
