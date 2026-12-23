"""Descriptions and input schemas for the SerpApi tools.

The search and extract descriptions follow the serpapi-mcp tools. MCP resource
references point to the serpapi_engines tool instead.
"""

from __future__ import annotations

SEARCH_DESCRIPTION = """Universal search tool supporting all SerpApi engines and result types.

When to use:
    - Any query needing live, structured SERP data: web results, news, product listings, job postings, local businesses, flight/hotel prices, video results, images, stock/weather cards, knowledge graph entities.

Engine discovery with the serpapi_engines tool:
    - Not needed for a web search: {"params": {"q": "..."}} searches Google Light.
    - serpapi_engines with no arguments lists all engines supported by this tool.
    - serpapi_engines with {"engine": "<engine>"} provides engine-specific parameters and supported options.
    - Example: {"engine": "google_news"}

Input schema:
    params: JSON object containing SerpApi engine parameters.
        Common parameters:
            - q: Search query. Required for most engines.
            - engine: SerpApi engine name. Defaults to "google_light".
            - location: Optional geographic location for localized results.
            - output: Optional response format. Omit for JSON (default), or set to "md" for Markdown.

        Engine-specific parameters are available from serpapi_engines.

    mode: Response mode. Defaults to "complete".
        - "complete": Return the full SerpApi response.
        - "compact": Remove metadata fields from JSON responses. Markdown is returned unchanged.

Output:
    Serialized JSON or unchanged Markdown. Failures start with "Error:" and are marked as tool errors.

Required parameters:
    Searches check required engine parameters using the engine catalog and engine-specific rules.
    Flights need airports and dates, and directions need both endpoints.
    Hotels require stay dates and either a destination query or a property_token from an earlier result.
    YouTube filters and queryless feeds can use sp alone. When paginating a text search, repeat the original search_query with sp.
    When any are missing, no search runs and the error names them.

Examples:
    Weather: {"params": {"q": "weather in London", "engine": "google"}, "mode": "complete"}
    Stock: {"params": {"q": "AAPL stock", "engine": "google"}, "mode": "complete"}
    General: {"params": {"q": "coffee shops", "engine": "google_light", "location": "Austin, TX"}, "mode": "complete"}
    Compact: {"params": {"q": "news"}, "mode": "compact"}
    Markdown: {"params": {"q": "news", "output": "md"}}

Supported engines include (not limited to):
    - google
    - google_light
    - google_flights
    - google_hotels
    - google_images
    - google_news
    - google_local
    - google_shopping
    - google_jobs
    - bing
    - yahoo
    - duckduckgo
    - youtube
    - baidu
    - ebay
"""

EXTRACT_DESCRIPTION = """Extract content from a public http(s) URL, discover site URLs, or crawl pages.

API options go in params: url is required; params.mode is scrape (default), map, or crawl. Call serpapi_engines with {"engine": "extract"} for all options.

Top-level mode controls the response:
- complete (default): full JSON.
- compact: native Markdown by default.

params.output selects the format and overrides either default:
- "md": return native Markdown unchanged in either response mode.
- "json": return JSON, with filtering determined by the response mode.

Compact JSON removes metadata. For scrape responses containing markdown, it also keeps only markdown and any error field. include_markdown=false or an explicit json_restrictor skips this extra filtering. Map/crawl and responses without markdown keep their remaining fields. Use complete with output="json" for full JSON.

Crawl max_pages defaults to 10 (maximum 100). Each successfully extracted, uncached page consumes one credit.

Examples:
Full scrape JSON: {"params":{"url":"https://example.com"},"mode":"complete"}
Scrape Markdown: {"params":{"url":"https://example.com"},"mode":"compact"}
Map URLs as JSON: {"params":{"url":"https://example.com","mode":"map"},"mode":"complete"}
Crawl pages as Markdown: {"params":{"url":"https://example.com","mode":"crawl","max_pages":2},"mode":"compact"}
"""

ENGINES_DESCRIPTION = """List the SerpApi engines that serpapi_search supports, or get one engine's parameters.

- No arguments: the identifiers of all engines, such as google, google_news, amazon, and youtube.
- {"engine": "<engine>"}: that engine's parameters, required flags, and supported options. params are engine-specific; common_params are shared SerpApi parameters.

A web search doesn't need it: call serpapi_search with {"params": {"q": "..."}}. Use it only when you don't know an engine's identifier or the parameters you need. Some schemas are long; Google's is about 25 KB. It reads a catalog bundled with the plugin and uses no search credits.
"""

SEARCH_SCHEMA = {
    "type": "object",
    "properties": {
        "params": {
            "type": "object",
            "description": (
                "SerpApi engine parameters, such as q, engine, location, and output. "
                "engine defaults to google_light."
            ),
            "additionalProperties": True,
        },
        "mode": {
            "type": "string",
            "description": (
                "complete (default) returns the full response; compact removes "
                "metadata fields from JSON responses."
            ),
            "default": "complete",
        },
    },
    "additionalProperties": False,
}

EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "params": {
            "type": "object",
            "description": (
                "Extract API parameters: url (required), mode (scrape, map, or crawl), "
                "output, and the other options from serpapi_engines."
            ),
            "additionalProperties": True,
        },
        "mode": {
            "type": "string",
            "description": (
                "complete (default) returns full JSON; compact returns native Markdown "
                "unless params.output is json."
            ),
            "default": "complete",
        },
    },
    "additionalProperties": False,
}

ENGINES_SCHEMA = {
    "type": "object",
    "properties": {
        "engine": {
            "type": "string",
            "description": "Engine identifier, such as google_news. Omit to list all engines.",
        },
    },
    "additionalProperties": False,
}
