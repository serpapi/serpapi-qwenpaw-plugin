"""Limit how many SerpApi searches one request to the agent can use.

`SERPAPI_MAX_SEARCHES_PER_REQUEST` is optional. When it is set, the plugin
counts every request it sends to SerpApi while the agent answers one message,
and sends no more once the count reaches the limit. A crawl counts as the
pages it may extract, because SerpApi charges a crawl for each page.

This module has no QwenPaw imports; `plugin.py` tells it when a request starts.
"""

from __future__ import annotations

import logging
import os
import threading
from collections import OrderedDict
from collections.abc import Hashable
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)

LIMIT_ENV = "SERPAPI_MAX_SEARCHES_PER_REQUEST"
# SerpApi extracts this many pages when a crawl does not set max_pages.
DEFAULT_CRAWL_PAGES = 10
MAX_TRACKED_REQUESTS = 1024


class LimitError(ValueError):
    """A safe, user-facing message about a limit that cannot be read."""


def _digits(text: str) -> int | None:
    """Read a short run of digits. Python refuses to convert very long ones."""
    text = text.strip()
    if text.isascii() and text.isdigit() and len(text) <= 9:
        return int(text)
    return None


def read_limit() -> int | None:
    """Return the limit set in the environment, or None when there is none."""
    raw = os.environ.get(LIMIT_ENV, "").strip()
    if not raw:
        return None
    limit = _digits(raw)
    if limit is None or limit < 1:
        # Sending nothing is safer than treating a mistyped limit as no limit.
        raise LimitError(
            f"{LIMIT_ENV} must be a whole number of 1 or more. Correct it under "
            "Environments in the QwenPaw Console, or remove it to search without a limit."
        )
    return limit


def _searches(count: int) -> str:
    return "1 SerpApi search" if count == 1 else f"{count} SerpApi searches"


def _pages(count: int) -> str:
    return "1 page" if count == 1 else f"{count} pages"


def _whole_number(value: Any) -> int | None:
    """Read a page count a model may send as a number or as text."""
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, str):
        value = _digits(value)
    return value if isinstance(value, int) and value >= 1 else None


class SearchCounts:
    """The searches used so far by each request, most recent requests last."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._used: OrderedDict[Hashable, int] = OrderedDict()

    def start(self, request: Hashable) -> None:
        """Count from zero again: a new request has started."""
        with self._lock:
            self._used[request] = 0
            self._used.move_to_end(request)
            while len(self._used) > MAX_TRACKED_REQUESTS:
                self._used.popitem(last=False)

    def take(self, request: Hashable, wanted: int, limit: int) -> tuple[int, int]:
        """Set aside up to `wanted` searches before they are sent.

        Return how many were granted and how many the request had left. Tool
        calls can run at the same time, so this happens under a lock.
        """
        with self._lock:
            used = self._used.get(request)
            if used is not None:
                left = max(limit - used, 0)
                granted = min(wanted, left)
                self._used[request] = used + granted
                self._used.move_to_end(request)
                return granted, left
        # Nothing announced this request, for example after the plugin was updated
        # while the agent was answering. Nothing would reset a count either, so the
        # limit covers this call alone.
        logger.warning(
            "No request start was seen for a SerpApi call, so %s covers it alone", LIMIT_ENV
        )
        return min(wanted, limit), limit


@dataclass
class SearchLimit:
    """The limit as it applies to one tool call."""

    counts: SearchCounts
    request: Hashable
    maximum: int
    note: str | None = None

    def admit(self, params: dict[str, Any]) -> str | None:
        """Count a request that is about to be sent to SerpApi.

        A crawl is lowered to the pages the request has left. Return an error
        message when the request must not be sent.
        """
        engine = params.get("engine")
        if not isinstance(engine, str):
            # A list of names would still reach SerpApi as an engine, uncounted.
            return "Error: engine must be the name of one SerpApi engine."
        crawl = (
            engine.strip().lower() == "extract"
            and str(params.get("mode") or "").strip().lower() == "crawl"
        )
        wanted = 1
        if crawl:
            pages = params.get("max_pages")
            wanted = DEFAULT_CRAWL_PAGES if pages in (None, "") else _whole_number(pages)
            if wanted is None:
                return "Error: max_pages must be a whole number of 1 or more."

        granted, left = self.counts.take(self.request, wanted, self.maximum)
        if granted == 0:
            return (
                f"Error: Search limit reached. This request has used its limit of "
                f"{_searches(self.maximum)} ({LIMIT_ENV}={self.maximum}). "
                "Do not call SerpApi again for this request. Answer with the results "
                "you already have, and tell the user that the search limit was reached."
            )
        if crawl:
            # Always name the page count, so SerpApi extracts no more than was counted.
            params["max_pages"] = granted
            if granted < wanted:
                self.note = (
                    f"Note: this crawl was limited to {_pages(granted)}, because the request "
                    f"had {left} of its {_searches(self.maximum)} left "
                    f"({LIMIT_ENV}={self.maximum})."
                )
        return None
