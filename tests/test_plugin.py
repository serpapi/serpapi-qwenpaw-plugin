"""Load the packaged plugin in QwenPaw's test host, with SerpApi mocked."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import threading
from pathlib import Path

import httpx
import pytest

pytest.importorskip("qwenpaw.plugins.testing")

from qwenpaw.plugins import ToolInputError  # noqa: E402
from qwenpaw.plugins.testing import PluginTestHost  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOOLS = {"serpapi_search", "serpapi_extract", "serpapi_engines"}

_spec = importlib.util.spec_from_file_location("package", ROOT / "scripts" / "package.py")
package = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(package)


@pytest.fixture
def plugin_dir(tmp_path: Path) -> Path:
    # Load the files that ship in the ZIP. A checkout's .venv must not be
    # inside the directory QwenPaw loads, or QwenPaw treats it as plugin code.
    return package.stage(tmp_path / "plugin")


def test_package_holds_only_what_the_plugin_reads(tmp_path: Path) -> None:
    staged = package.stage(tmp_path / "plugin")
    files = [path.relative_to(staged) for path in staged.rglob("*") if path.is_file()]

    assert {path.parts[0] for path in files} == {
        "plugin.json",
        "main.py",
        "README.md",
        "README_zh.md",
        "LICENSE",
        "src",
    }
    assert not [path for path in files if path.name.startswith(".")]
    # The catalog generator fetches a web page and rewrites files, and needs
    # packages the plugin does not declare. It must stay out of the package.
    for path in files:
        if path.suffix == ".py":
            source = (staged / path).read_text(encoding="utf-8")
            for name in ("urlopen", "bs4", "markdownify", "filelock", "subprocess"):
                assert name not in source, f"{path} mentions {name}"


def text_of(result) -> str:
    return "".join(getattr(block, "text", "") or "" for block in result.content)


def test_plugin_registers_and_runs_every_tool(
    tmp_path, plugin_dir, monkeypatch, serpapi_requests
) -> None:
    monkeypatch.setenv("SERPAPI_API_KEY", "env-key")

    async def scenario() -> None:
        async with PluginTestHost(tmp_path / "host") as host:
            context = await host.load(plugin_dir)
            assert context.plugin_id == "serpapi"
            assert TOOLS <= set(await host.available_tools())

            result = await host.call_tool(
                "serpapi_search", {"params": {"q": "咖啡", "engine": "baidu"}}
            )
            assert not result.is_error, text_of(result)
            assert json.loads(text_of(result)) == {"organic_results": []}
            params = serpapi_requests[-1]["params"]
            assert params["engine"] == "baidu"
            assert params["q"] == "咖啡"
            assert params["api_key"] == "env-key"

            result = await host.call_tool(
                "serpapi_extract",
                {"params": {"url": "https://example.com", "output": "json"}},
            )
            assert not result.is_error, text_of(result)
            assert serpapi_requests[-1]["params"]["api_key"] == "env-key"
            assert serpapi_requests[-1]["params"]["engine"] == "extract"

            index = json.loads(text_of(await host.call_tool("serpapi_engines", {})))
            assert "google_light" in index["engines"]
            requests_before = len(serpapi_requests)
            schema = await host.call_tool("serpapi_engines", {"engine": "google_flights"})
            assert json.loads(text_of(schema))["engine"] == "google_flights"
            assert len(serpapi_requests) == requests_before

            # QwenPaw validates arguments against the input schema first.
            with pytest.raises(ToolInputError):
                await host.call_tool("serpapi_search", {"q": "coffee"})

            unloaded = await host.unload(context.plugin_id)
            assert unloaded.clean

    asyncio.run(scenario())


def test_missing_key_and_api_errors_reach_the_agent(
    tmp_path, plugin_dir, monkeypatch, serpapi_requests
) -> None:
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)

    async def scenario() -> None:
        async with PluginTestHost(tmp_path / "host") as host:
            await host.load(plugin_dir)

            missing = await host.call_tool("serpapi_search", {"params": {"q": "coffee"}})
            assert missing.is_error
            assert "SERPAPI_API_KEY is not set" in text_of(missing)
            assert not serpapi_requests

            serpapi_requests.responder = lambda url, kwargs: httpx.Response(
                401, json={"error": "Invalid API key secret-key."}
            )
            # QwenPaw applies a saved environment variable without reloading plugins.
            # A pasted key often carries a space or a line break.
            monkeypatch.setenv("SERPAPI_API_KEY", "  secret-key\n")
            rejected = await host.call_tool("serpapi_search", {"params": {"q": "coffee"}})
            assert rejected.is_error
            assert text_of(rejected) == "Error: SerpApi rejected the API key"
            assert serpapi_requests[-1]["params"]["api_key"] == "secret-key"

    asyncio.run(scenario())


def test_search_limit_covers_one_request_and_starts_again_with_the_next(
    tmp_path, plugin_dir, monkeypatch, serpapi_requests
) -> None:
    monkeypatch.setenv("SERPAPI_API_KEY", "env-key")
    monkeypatch.setenv("SERPAPI_MAX_SEARCHES_PER_REQUEST", "2")

    async def scenario() -> None:
        async with PluginTestHost(tmp_path / "host") as host:
            await host.load(plugin_dir)

            async def new_message(session: str) -> None:
                # QwenPaw runs the pre_dispatch hooks once for each message to an agent.
                started = await host.run_hooks("pre_dispatch", session_id=session)
                assert started.action == "continue"

            async def search(session: str, query: str = "coffee"):
                return await host.call_tool(
                    "serpapi_search", {"params": {"q": query}}, session_id=session
                )

            await new_message("chat-1")
            assert not (await search("chat-1")).is_error
            assert not (await search("chat-1", "tea")).is_error
            refused = await search("chat-1", "milk")
            assert refused.is_error
            assert "Search limit reached" in text_of(refused)
            assert "SERPAPI_MAX_SEARCHES_PER_REQUEST=2" in text_of(refused)
            assert len(serpapi_requests) == 2

            # Looking up engines sends nothing to SerpApi, so it is never limited.
            index = await host.call_tool("serpapi_engines", {}, session_id="chat-1")
            assert not index.is_error

            # Another chat has its own count.
            await new_message("chat-2")
            assert not (await search("chat-2")).is_error
            assert (await search("chat-1")).is_error

            # The next message in the first chat counts from zero again.
            await new_message("chat-1")
            assert not (await search("chat-1")).is_error
            assert len(serpapi_requests) == 4

            # A saved environment variable applies without reloading the plugin.
            monkeypatch.setenv("SERPAPI_MAX_SEARCHES_PER_REQUEST", "1")
            assert (await search("chat-1")).is_error
            monkeypatch.delenv("SERPAPI_MAX_SEARCHES_PER_REQUEST")
            for _ in range(3):
                assert not (await search("chat-1")).is_error
            assert len(serpapi_requests) == 7

    asyncio.run(scenario())


def test_search_limit_caps_a_crawl_and_tells_the_agent(
    tmp_path, plugin_dir, monkeypatch, serpapi_requests
) -> None:
    monkeypatch.setenv("SERPAPI_API_KEY", "env-key")
    monkeypatch.setenv("SERPAPI_MAX_SEARCHES_PER_REQUEST", "5")
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(
        200, json={"pages": [{"url": "https://example.com"}]}
    )

    async def scenario() -> None:
        async with PluginTestHost(tmp_path / "host") as host:
            await host.load(plugin_dir)
            await host.run_hooks("pre_dispatch", session_id="chat")
            await host.call_tool(
                "serpapi_search", {"params": {"q": "coffee"}}, session_id="chat"
            )

            crawl = await host.call_tool(
                "serpapi_extract",
                {"params": {"url": "https://example.com", "mode": "crawl", "output": "json"}},
                session_id="chat",
            )

            assert not crawl.is_error, text_of(crawl)
            assert serpapi_requests[-1]["params"]["max_pages"] == 4
            result, note = text_of(crawl).rsplit("\n\n", 1)
            assert json.loads(result) == {"pages": [{"url": "https://example.com"}]}
            assert note == (
                "Note: this crawl was limited to 4 pages, because the request had 4 of its "
                "5 SerpApi searches left (SERPAPI_MAX_SEARCHES_PER_REQUEST=5)."
            )

            refused = await host.call_tool(
                "serpapi_extract", {"params": {"url": "https://example.com"}}, session_id="chat"
            )
            assert "Search limit reached" in text_of(refused)
            assert len(serpapi_requests) == 2

    asyncio.run(scenario())


def test_search_limit_counts_each_agent_separately(
    tmp_path, plugin_dir, monkeypatch, serpapi_requests
) -> None:
    monkeypatch.setenv("SERPAPI_API_KEY", "env-key")
    monkeypatch.setenv("SERPAPI_MAX_SEARCHES_PER_REQUEST", "1")

    async def scenario() -> None:
        async with PluginTestHost(tmp_path / "host") as host:
            await host.load(plugin_dir)

            async def search(agent: str):
                return await host.call_tool(
                    "serpapi_search",
                    {"params": {"q": "coffee"}},
                    workspace_id=agent,
                    session_id="chat",
                )

            await host.run_hooks("pre_dispatch", workspace_id="agent-a", session_id="chat")
            assert not (await search("agent-a")).is_error

            # Another agent starting a request, even under the same session id,
            # must not hand the first agent a new allowance.
            await host.run_hooks("pre_dispatch", workspace_id="agent-b", session_id="chat")
            assert (await search("agent-a")).is_error
            assert not (await search("agent-b")).is_error
            assert len(serpapi_requests) == 2

    asyncio.run(scenario())


def test_a_capped_crawl_that_fails_returns_only_the_error(
    tmp_path, plugin_dir, monkeypatch, serpapi_requests
) -> None:
    monkeypatch.setenv("SERPAPI_API_KEY", "env-key")
    monkeypatch.setenv("SERPAPI_MAX_SEARCHES_PER_REQUEST", "3")
    serpapi_requests.responder = lambda url, kwargs: httpx.Response(500)

    async def scenario() -> None:
        async with PluginTestHost(tmp_path / "host") as host:
            await host.load(plugin_dir)
            await host.run_hooks("pre_dispatch", session_id="chat")

            crawl = await host.call_tool(
                "serpapi_extract",
                {"params": {"url": "https://example.com", "mode": "crawl"}},
                session_id="chat",
            )

            assert serpapi_requests[-1]["params"]["max_pages"] == 3
            assert crawl.is_error
            assert text_of(crawl) == "Error: SerpApi upstream error (HTTP 500); try again shortly"

    asyncio.run(scenario())


def test_a_mistyped_search_limit_stops_searches_and_says_why(
    tmp_path, plugin_dir, monkeypatch, serpapi_requests
) -> None:
    monkeypatch.setenv("SERPAPI_API_KEY", "env-key")
    monkeypatch.setenv("SERPAPI_MAX_SEARCHES_PER_REQUEST", "five")

    async def scenario() -> None:
        async with PluginTestHost(tmp_path / "host") as host:
            await host.load(plugin_dir)
            await host.run_hooks("pre_dispatch")

            for tool, params in (
                ("serpapi_search", {"q": "coffee"}),
                ("serpapi_extract", {"url": "https://example.com"}),
            ):
                result = await host.call_tool(tool, {"params": params})
                assert result.is_error
                assert text_of(result).startswith(
                    "Error: SERPAPI_MAX_SEARCHES_PER_REQUEST must be a whole number of 1 or more."
                )
            assert not serpapi_requests

    asyncio.run(scenario())


def test_plugin_can_be_reinstalled_and_updated(
    tmp_path, monkeypatch, serpapi_requests
) -> None:
    # QwenPaw 2.3.1 and earlier reject reinstalling or updating a plugin whose
    # tools declare settings fields (agentscope-ai/QwenPaw#9266).
    monkeypatch.setenv("SERPAPI_API_KEY", "env-key")
    current = package.stage(tmp_path / "current")
    newer = package.stage(tmp_path / "newer")
    manifest_path = newer / "plugin.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["version"] = "99.0.0"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    async def scenario() -> None:
        async with PluginTestHost(tmp_path / "host") as host:
            assert (await host.install(current)).ok
            reinstalled = await host.install(current, replace=True)
            assert reinstalled.ok, reinstalled.errors
            updated = await host.install(newer, replace=True)
            assert updated.ok, updated.errors
            assert updated.version == "99.0.0"

            result = await host.call_tool("serpapi_search", {"params": {"q": "coffee"}})
            assert not result.is_error, text_of(result)
            assert serpapi_requests[-1]["params"]["api_key"] == "env-key"

    asyncio.run(scenario())


def test_qwenpaw_can_stop_a_search_that_is_still_waiting(
    tmp_path, plugin_dir, monkeypatch, serpapi_requests
) -> None:
    # QwenPaw cannot stop a synchronous handler before its HTTP request ends,
    # which can take as long as the request timeout. Until then a stopped chat
    # keeps running and the plugin cannot be updated.
    monkeypatch.setenv("SERPAPI_API_KEY", "env-key")
    waiting, release = threading.Event(), threading.Event()

    def slow(url, kwargs):
        waiting.set()
        release.wait(30)
        return httpx.Response(200, json={"organic_results": []})

    serpapi_requests.responder = slow

    async def start_search(host) -> asyncio.Task:
        waiting.clear()
        call = asyncio.create_task(
            host.call_tool("serpapi_search", {"params": {"q": "coffee"}})
        )
        assert await asyncio.to_thread(waiting.wait, 10)
        return call

    async def scenario() -> None:
        try:
            async with PluginTestHost(tmp_path / "host") as host:
                context = await host.load(plugin_dir)

                call = await start_search(host)
                call.cancel()
                done, _ = await asyncio.wait({call}, timeout=2)
                assert done, "the search was still running 2 seconds after it was stopped"
                assert call.cancelled()

                call = await start_search(host)
                reloaded = await host.reload(context.plugin_id, interrupt_tasks=True)
                assert reloaded.ok, reloaded.errors
                await asyncio.wait({call}, timeout=2)
                assert call.done()
        finally:
            release.set()

    asyncio.run(scenario())
