"""Register the SerpApi tools with QwenPaw's plugin SDK."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from typing import Any

from qwenpaw.plugins import PluginContext
from qwenpaw.plugins.hooks import HookContext, HookPhase, HookResult, HookSpec
from qwenpaw.plugins.tools import ToolContext, ToolResult, ToolSpec

from . import limits, schemas, tools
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


def _request(context: ToolContext) -> tuple[str, str]:
    """Name the request a call belongs to: one agent answering in one session."""
    return (context.workspace_id, context.session_id)


class Plugin:
    def __init__(self) -> None:
        self._counts = limits.SearchCounts()

    async def new_request(self, request: HookContext) -> HookResult:
        """Count searches from zero again. QwenPaw calls this when a request starts.

        It is async so that QwenPaw runs it in place: a synchronous hook would
        take a worker thread on every request in the app.
        """
        self._counts.start(_request(request))
        return HookResult()

    # The search and extract handlers are async and wait for SerpApi in a worker
    # thread, as serpapi-mcp does. QwenPaw can then stop a call at once when a chat
    # is stopped or the plugin is updated. It cannot stop a synchronous handler
    # until the HTTP request ends.

    async def _run(
        self,
        tool: Callable[..., tools.TextResult],
        call: ToolContext,
        arguments: dict[str, Any],
    ) -> ToolResult:
        try:
            maximum = limits.read_limit()
        except limits.LimitError as exc:
            return ToolResult.text(f"Error: {exc}", is_error=True)
        limit = None
        if maximum is not None:
            limit = limits.SearchLimit(self._counts, _request(call), maximum)

        output = await asyncio.to_thread(
            tool,
            arguments.get("params"),
            arguments.get("mode", "complete"),
            api_key=_api_key(),
            limit=limit,
        )
        if limit is not None and limit.note and not output.is_error:
            output = tools.TextResult(f"{output.content}\n\n{limit.note}")
        return _result(output)

    async def search(self, call: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        return await self._run(tools.search, call, arguments)

    async def extract(self, call: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        return await self._run(tools.extract, call, arguments)

    def engines(self, call: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        del call
        return _result(tools.engines(arguments.get("engine")))

    def register(self, context: PluginContext) -> None:
        context.register_hook(
            HookSpec(
                name="serpapi_search_limit",
                phase=HookPhase.PRE_DISPATCH,
                handler=self.new_request,
            )
        )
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
