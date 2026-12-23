"""Register the SerpApi tools with QwenPaw's plugin SDK."""

from __future__ import annotations

import os
from typing import Any

from qwenpaw.plugins import PluginContext
from qwenpaw.plugins.tools import ToolContext, ToolResult, ToolSpec

from . import schemas, tools
from .client import API_KEY_ENV

ICON = "🔎"


def _api_key() -> str:
    """Read SERPAPI_API_KEY, which QwenPaw sets from its Environments page.

    The tools declare no settings fields of their own. On QwenPaw 2.3.1 and
    earlier, a tool with settings fields cannot be reinstalled or updated
    (agentscope-ai/QwenPaw#9266).
    """
    return os.environ.get(API_KEY_ENV, "").strip()


def _result(output: tools.TextResult) -> ToolResult:
    return ToolResult.text(output.content, is_error=output.is_error)


class Plugin:
    def search(self, call: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        del call
        return _result(
            tools.search(
                arguments.get("params"),
                arguments.get("mode", "complete"),
                api_key=_api_key(),
            )
        )

    def extract(self, call: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        del call
        return _result(
            tools.extract(
                arguments.get("params"),
                arguments.get("mode", "complete"),
                api_key=_api_key(),
            )
        )

    def engines(self, call: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        del call
        return _result(tools.engines(arguments.get("engine")))

    def register(self, context: PluginContext) -> None:
        for name, description, schema, handler in (
            ("serpapi_search", schemas.SEARCH_DESCRIPTION, schemas.SEARCH_SCHEMA, self.search),
            ("serpapi_extract", schemas.EXTRACT_DESCRIPTION, schemas.EXTRACT_SCHEMA, self.extract),
            ("serpapi_engines", schemas.ENGINES_DESCRIPTION, schemas.ENGINES_SCHEMA, self.engines),
        ):
            context.register_tool(
                ToolSpec(
                    name=name,
                    description=description,
                    input_schema=schema,
                    handler=handler,
                    enabled=True,
                    icon=ICON,
                )
            )


plugin = Plugin()
