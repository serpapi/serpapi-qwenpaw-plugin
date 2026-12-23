# Contributing to `serpapi-qwenpaw-plugin`

Thanks for helping improve the SerpApi plugin for QwenPaw.

## Development setup

Install the locked development environment with
[`uv`](https://docs.astral.sh/uv/). It includes QwenPaw, which supports
Python 3.11 to 3.13:

```bash
uv sync --locked --dev
```

## Tests and checks

Run the linter and offline test suite before opening a pull request:

```bash
uv run ruff check .
uv run pytest -m "not live"
```

The offline suite loads the packaged plugin in QwenPaw's `PluginTestHost` and calls each tool with SerpApi mocked.

The live suite makes real requests through the search and extract tools. It checks JSON, compact, and Markdown search responses, several engines, required parameters for flights, empty results, a rejected key, and Extract's scrape, map, and crawl modes. It uses about 14 search credits, and live crawls are capped at two pages:

```bash
SERPAPI_API_KEY=your_private_api_key uv run pytest -m live
```

Pull requests from branches in this repository to `main` run this live suite
after the offline test matrix passes. The repository must have a
`SERPAPI_API_KEY` GitHub Actions secret for the job to authenticate. GitHub does
not expose Actions secrets to pull requests from forks or Dependabot, so the
live job is intentionally skipped for those pull requests.

To check the packaged plugin the way QwenPaw does, build the ZIP and run QwenPaw's plugin checker on its contents:

```bash
uv run python scripts/package.py
unzip -q dist/serpapi-qwenpaw-plugin-*.zip -d /tmp/serpapi-plugin
uv run python -m qwenpaw.plugins.check /tmp/serpapi-plugin/serpapi-qwenpaw-plugin --runtime
```

## Code shared with other SerpApi plugins

Keep these files close to their sources, so fixes can move between the plugins:

| File | Source |
|---|---|
| `src/serpapi_qwenpaw_plugin/client.py` | `client.py` in [serpapi-hermes-plugin](https://github.com/serpapi/serpapi-hermes-plugin). The key is passed in, and the missing-key message points to QwenPaw's Environments page. |
| `src/serpapi_qwenpaw_plugin/markdown.py` | `response_error` from `markdown.py` in serpapi-hermes-plugin |
| `src/serpapi_qwenpaw_plugin/engine_input_rules.py` | `src/engine_input_rules.py` in [serpapi-mcp](https://github.com/serpapi/serpapi-mcp) |
| `src/serpapi_qwenpaw_plugin/engine_catalog.py` | `src/engine_catalog.py` in serpapi-mcp, without runtime regeneration |
| `src/serpapi_qwenpaw_plugin/tools.py` and `schemas.py` | The `search` and `extract` tools and the engine resources in serpapi-mcp. MCP clients read resources only when asked, but `serpapi_engines` is a tool the model can call, so the descriptions tell it to skip the lookup for a web search. |

QwenPaw-specific code lives in `plugin.py`, `main.py`, and `plugin.json`.

## Engine catalog

`serpapi_engines` and the required-parameter checks read the catalog in `src/serpapi_qwenpaw_plugin/engines/`. It is generated from the [SerpApi Playground](https://serpapi.com/playground) and committed, because QwenPaw installs plugins without a build step. Refresh it when SerpApi adds engines or parameters:

```bash
uv sync --locked --dev --group catalog
uv run python build-engines.py
```

The script writes every engine file and the `.catalog` manifest together. Commit them together: the tests fail when an engine file doesn't match the manifest.

## Pull requests

- Keep each pull request focused on one change.
- Add or update tests when behavior changes.
- Update the documentation when the user-facing workflow changes.
- Make sure the linter and offline test suite pass.

## Releasing

Releases are published from
[`serpapi/serpapi-qwenpaw-plugin`](https://github.com/serpapi/serpapi-qwenpaw-plugin).
Publishing a GitHub Release builds the plugin ZIP and attaches it to the release.

1. Set the same version in `pyproject.toml` and `plugin.json`, and refresh the lock file:

   ```bash
   uv version 0.1.0
   uv lock
   ```

   The tests fail when the two versions differ.

2. Run the same checks used by CI:

   ```bash
   uv sync --locked --dev
   uv run ruff check .
   uv run pytest
   uv run python scripts/package.py
   ```

3. Merge the version change into `main` and wait for CI to pass.
4. On GitHub, create and publish a release whose tag is `v` followed by the
   version, such as `v0.1.0`.

The **Attach the plugin ZIP to a release** workflow tests every supported Python version, checks that the tag matches `plugin.json`, builds the ZIP, and runs QwenPaw's plugin checker on it. It then attaches `serpapi-qwenpaw-plugin-<version>.zip` and an unversioned `serpapi-qwenpaw-plugin.zip`. The README's install URL points to the unversioned file of the latest release.

### Plugin Market

The QwenPaw Plugin Market is hosted on the [AgentScope Platform](https://platform.agentscope.io/plugins). After a release, publish the same version there:

1. Sign in to the AgentScope Platform with the `serpapi` GitHub account, so the listing's owner matches the plugin's author. QwenPaw then offers updates to users who installed from a URL too.
2. Upload the release's `serpapi-qwenpaw-plugin-<version>.zip`, or give the release asset's URL.
3. Add the changelog for the version.

The Platform runs a security scan on each version before it becomes public.
