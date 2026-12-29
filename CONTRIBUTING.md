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

A plain `uv run pytest` also skips the live suite, so an exported key never spends credits by accident. CI runs only the offline suite, so the repository needs no SerpApi key. Run the live suite yourself before a release.

To check the packaged plugin the way QwenPaw does, build the ZIP and run QwenPaw's plugin checker on its contents:

```bash
uv run python scripts/package.py
unzip -q dist/serpapi-qwenpaw-plugin-*.zip -d /tmp/serpapi-plugin
uv run python -m qwenpaw.plugins.check /tmp/serpapi-plugin/serpapi-qwenpaw-plugin --runtime
```

## The two READMEs

`README_zh.md` is the Chinese translation of `README.md`, and both ship in the plugin ZIP. The Plugin Market shows `README_zh.md` to readers using its Chinese site and `README.md` to everyone else. Change both files together. The tests fail when their commands, tool names, links, or sections differ.

## Code shared with other SerpApi plugins

Keep these files close to their sources, so fixes can move between the plugins:

| File | Source |
|---|---|
| `src/serpapi_qwenpaw_plugin/client.py` | `client.py` in [serpapi-hermes-plugin](https://github.com/serpapi/serpapi-hermes-plugin) |
| `src/serpapi_qwenpaw_plugin/markdown.py` | `response_error` from `markdown.py` in serpapi-hermes-plugin |
| `src/serpapi_qwenpaw_plugin/engine_input_rules.py` | `src/engine_input_rules.py` in [serpapi-mcp](https://github.com/serpapi/serpapi-mcp), as of commit `70ead08` (2026-12-23). It names UTF-8 when it reads the catalog. |
| `build-engines.py` | `src/engine_catalog.py` and `build-engines.py` in serpapi-mcp, as of commit `70ead08` (2026-12-23). `src/serpapi_qwenpaw_plugin/engine_catalog.py` keeps only the catalog's location. |
| `src/serpapi_qwenpaw_plugin/tools.py` and `schemas.py` | The `search` and `extract` tools and the engine resources in serpapi-mcp. MCP clients read resources only when asked, but `serpapi_engines` is a tool the model can call, so the descriptions tell it to skip the lookup for a web search. |

QwenPaw-specific code lives in `plugin.py`, `main.py`, and `plugin.json`. `limits.py` is this plugin's own too: it holds the optional per-request search limit (`SERPAPI_MAX_SEARCHES_PER_REQUEST`), and `plugin.py` restarts its count from a QwenPaw request hook.

## Engine catalog

`serpapi_engines` and the required-parameter checks read the catalog in `src/serpapi_qwenpaw_plugin/engines/`. It is generated from the [SerpApi Playground](https://serpapi.com/playground) and committed, because QwenPaw installs plugins without a build step. Refresh it when SerpApi adds engines or parameters:

```bash
uv sync --locked --dev --group catalog
uv run python build-engines.py
```

The script writes every engine file and the `.catalog` manifest together. Commit them together: the tests fail when an engine file doesn't match the manifest.

The script and the manifest stay out of the plugin ZIP. The script fetches a web page, rewrites files, and needs the `catalog` packages, none of which the installed plugin does. Keep it that way, so the packaged plugin contacts only `serpapi.com/search`.

## Pull requests

- Keep each pull request focused on one change.
- Add or update tests when behavior changes.
- Update the documentation when the user-facing workflow changes.
- Make sure the linter and offline test suite pass.

## Releasing

Releases are published from
[`serpapi/serpapi-qwenpaw-plugin`](https://github.com/serpapi/serpapi-qwenpaw-plugin).
Pushing a version tag builds the plugin ZIP and publishes a GitHub release with it.

1. Set the new version in `plugin.json` by hand. Then set the same version in `pyproject.toml` and refresh the lock file:

   ```bash
   uv version 0.1.0
   uv lock
   ```

   The tests fail when the two versions differ.

2. Run the same checks used by CI, and the live suite with your own key:

   ```bash
   uv sync --locked --dev
   uv run ruff check .
   uv run pytest -m "not live"
   SERPAPI_API_KEY=your_private_api_key uv run pytest -m live
   uv run python scripts/package.py
   ```

3. Merge the version change into `master` and wait for CI to pass.
4. Tag that commit with `v` followed by the version, and push the tag:

   ```bash
   git tag v0.1.0
   git push origin v0.1.0
   ```

The **Release the plugin ZIP** workflow tests every supported Python version, checks that the tag matches `plugin.json`, builds the ZIP, and runs QwenPaw's plugin checker on it. It then publishes the GitHub release with `serpapi-qwenpaw-plugin-<version>.zip` and an unversioned `serpapi-qwenpaw-plugin.zip` attached. The README's install URL points to the unversioned file of the latest release.

Don't create the release on GitHub first. The workflow creates it only after the ZIP is built, so the latest release always has the file the README links to. If a check fails, no release appears: fix the problem and push a new tag.

### Plugin Market

The QwenPaw Plugin Market is hosted on the [AgentScope Platform](https://platform.agentscope.io/plugins). After a release, publish the same version there:

1. Sign in to the AgentScope Platform with the account that owns the SerpApi listing. The listing's ID includes that account's name, so every version must come from the same account.
2. Upload the release's `serpapi-qwenpaw-plugin-<version>.zip`, or give the release asset's URL. Don't upload a ZIP built locally: `scripts/package.py` packages the working tree, which can differ from the released commit.
3. Add the changelog for the version.

The Platform runs a security scan on each version before it becomes public.
