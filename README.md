# SerpApi for QwenPaw

English | [中文](https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/README_zh.md)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/LICENSE)

Give [QwenPaw](https://github.com/agentscope-ai/QwenPaw) agents live search results from [SerpApi](https://serpapi.com/). With this plugin, QwenPaw searches Google, Bing, Baidu, Amazon, YouTube, Google Maps, and [200+ other engines](https://serpapi.com/search-engine-apis). It also reads, maps, and crawls web pages.

Install it from the Plugin Market. In the QwenPaw Console, open **Settings** → **Extension** → **Plugins**, select the **Plugin Market** tab, search for **SerpApi**, and click **Install**.

Then add your SerpApi API key under **Settings** → **Environments**. [Sign up for free](https://serpapi.com/users/sign_up) to get one.

## Set up

1. Get your API key. [Create a SerpApi account](https://serpapi.com/users/sign_up) or sign in, then copy the key from [serpapi.com/manage-api-key](https://serpapi.com/manage-api-key).

2. Install the plugin. In the QwenPaw Console, open **Settings** → **Extension** → **Plugins**, select the **Plugin Market** tab, search for **SerpApi**, and click **Install**. You don't need to restart QwenPaw.

3. Add your API key. In **Settings**, open **Environments** and add a variable named `SERPAPI_API_KEY` with your key as its value. Then save.

4. Start a new chat.

QwenPaw also has its own `web_search` tool, which uses a different search provider. To send every web search through SerpApi, switch off `web_search` on the agent's **Tools** page in **Settings**.

## Try it

Ask in plain language and QwenPaw picks the right engine.

- "Search the web for the Python 3.15 release notes."
- "Find top-rated coffee shops near Times Square."
- "Show me recent news about reusable rockets."
- "Search Baidu for 北京咖啡馆推荐."
- "Find USB-C cables on Amazon under $15."
- "Find upcoming events in Chennai."
- "Find four-star hotels in Kyoto for five nights next month."
- "Find the next triathlon in Singapore."
- "Compare nonstop flights from JFK to LAX next month."
- "Read https://www.python.org/about/ and summarize it."
- "Map docs.python.org and list the pages about asyncio."

## What QwenPaw can do

| You ask for | QwenPaw uses | SerpApi API |
|---|---|---|
| Web results, places, news, products, flights, hotels, videos, and more | `serpapi_search` | [Search engine APIs](https://serpapi.com/search-engine-apis) |
| A page, a site's URLs, or a crawl | `serpapi_extract` | [Extract API](https://serpapi.com/extract-api) |
| The engines SerpApi offers, and their options | `serpapi_engines` | None. The list ships with the plugin. |

One API key covers all of them. Searches and page reads use the search credits in your [SerpApi plan](https://serpapi.com/pricing). Cached results and engine lookups are free, and your [dashboard](https://serpapi.com/dashboard) shows your usage.

Results come as JSON by default. Ask for Markdown when you want shorter results that are easier to read.

## Page extraction

QwenPaw can read the web in three ways:

- Read one page. Ask QwenPaw to read or summarize a URL.
- Map a website. QwenPaw gets a list of the site's pages.
- Crawl a website. QwenPaw follows the site's links and reads each page on the way.

Before you crawl a site:

- A crawl uses one search credit for each page it extracts. It extracts up to 10 pages by default, and you can raise the limit to 100. Failed pages and cached responses are free.
- A page that needs JavaScript to show its content can come back incomplete.
- SerpApi respects each website's `robots.txt` and skips the pages a site blocks.

The [Extract API documentation](https://serpapi.com/extract-api) has the details.

## Limit searches

By default, an agent runs as many searches as it needs to answer you. To set a limit, open **Environments** in **Settings** and add a variable named `SERPAPI_MAX_SEARCHES_PER_REQUEST` with a whole number of 1 or more as its value, such as `5`.

- The limit covers one request: everything an agent does to answer one message. The next request starts a new count, so it isn't a daily or monthly limit.
- An agent that hands work to another agent starts a separate request for it, with its own count.
- Every search and page read sent to SerpApi counts as one, including the ones SerpApi answers from its cache.
- A crawl counts as the pages it may extract. The plugin lowers a crawl to the searches the request has left.
- Engine lookups don't count.

When a request reaches the limit, the plugin sends nothing more to SerpApi and tells the agent to answer with the results it has. Delete the variable to search without a limit.

## Your data

- The plugin sends your search queries, their options (such as location, dates, and filters), and the URLs you ask QwenPaw to read to `https://serpapi.com/search`, together with your API key. It contacts no other service.
- SerpApi's servers run each search and fetch each page, so the sites you read receive SerpApi's request, not one from your machine.
- QwenPaw stores `SERPAPI_API_KEY` encrypted with its other environment variables. The plugin removes the key from results and error messages before the model sees them.
- The plugin collects no telemetry, runs no shell commands or background processes, and reads none of your files.

SerpApi's [privacy policy and terms](https://serpapi.com/legal) cover the requests it receives.

## Update or remove

When a new version is out, **Update** appears next to SerpApi on the **Installed Plugins** tab under **Settings** → **Extension** → **Plugins**. Click it to update.

To remove the plugin, click **Uninstall** next to SerpApi on the same tab, or run:

```bash
qwenpaw plugin uninstall serpapi
```

Your API key stays under **Environments** until you delete it there.

## Troubleshooting

| You see | Do this |
|---|---|
| `SERPAPI_API_KEY is not set` | Add `SERPAPI_API_KEY` under **Environments**, as in step 3 of the setup. |
| `SerpApi rejected the API key` | Copy the key again from [serpapi.com/manage-api-key](https://serpapi.com/manage-api-key) and replace the saved value under **Environments**. |
| `SerpApi quota exhausted` | Your plan ran out of searches or hit its hourly limit. Check your [dashboard](https://serpapi.com/dashboard). |
| `Search limit reached` | The request used every search that `SERPAPI_MAX_SEARCHES_PER_REQUEST` allows. Send another message to continue, or raise the number under **Environments**. |
| The agent searches with `web_search` instead of SerpApi | Switch off `web_search` on the agent's **Tools** page in **Settings**, then start a new chat. |
| The agent has no SerpApi tools | Check that SerpApi is on the **Installed Plugins** tab under **Settings** → **Extension** → **Plugins**, and that `serpapi_search` and `serpapi_extract` are on in the agent's **Tools** page. Then start a new chat. |
| `produced no content for 30s` | Your model took too long to start answering, which can happen with a local model. Start QwenPaw with a longer limit, such as `QWENPAW_LLM_STREAM_FIRST_CONTENT_TIMEOUT=120 qwenpaw app`. |
| The install shows a compatibility warning | Update QwenPaw. The plugin needs QwenPaw 2.3.0 or later. |

For other problems, [open an issue](https://github.com/serpapi/serpapi-qwenpaw-plugin/issues).

## Other ways to install

The Plugin Market covers most setups. These cover the rest.

### From a URL

Each [release](https://github.com/serpapi/serpapi-qwenpaw-plugin/releases) includes the plugin as a ZIP file. Under **Settings** → **Extension** → **Plugins**, click **Install Plugin**, then paste this URL under **Install from URL**:

```text
https://github.com/serpapi/serpapi-qwenpaw-plugin/releases/latest/download/serpapi-qwenpaw-plugin.zip
```

You can also drop a downloaded ZIP file onto the **Install Plugin** dialog.

### From the command line

```bash
qwenpaw plugin install https://github.com/serpapi/serpapi-qwenpaw-plugin/releases/latest/download/serpapi-qwenpaw-plugin.zip
```

If QwenPaw is running, this installs the plugin into the running app. To update, run the same command with `--force`.

### From GitHub

To try changes before they reach a release, install the code on this repository's `master` branch:

```bash
qwenpaw plugin install https://github.com/serpapi/serpapi-qwenpaw-plugin/archive/refs/heads/master.zip --force
```

## Learn more

- [SerpApi search engine APIs](https://serpapi.com/search-engine-apis)
- [SerpApi MCP server](https://github.com/serpapi/serpapi-mcp)
- [QwenPaw plugin documentation](https://github.com/agentscope-ai/QwenPaw/blob/main/website/public/docs/plugins.en.md)

## Contributing

See [CONTRIBUTING.md](https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/CONTRIBUTING.md) for development setup, tests, and the release process.

## License

[MIT](https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/LICENSE)
