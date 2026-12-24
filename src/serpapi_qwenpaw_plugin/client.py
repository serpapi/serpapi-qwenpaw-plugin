"""Shared SerpApi HTTP client for the search and extract tools."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

import httpx

from .markdown import response_error

logger = logging.getLogger(__name__)

API_KEY_ENV = "SERPAPI_API_KEY"
ENDPOINT = "https://serpapi.com/search"
# SerpApi can take up to 90 seconds to answer a slow engine, such as an AI mode.
TIMEOUT_SECONDS = 90.0
EXTRACT_TIMEOUT_SECONDS = 90.0
MISSING_API_KEY = (
    f"{API_KEY_ENV} is not set. Add it under Environments in the QwenPaw Console. "
    "Get a key at https://serpapi.com/manage-api-key"
)


class SerpApiError(RuntimeError):
    """A safe, user-facing SerpApi request error."""


_API_KEY_IN_URL = re.compile(r"(\bapi_key=)[^&\s\"']+")


class _RedactApiKey(logging.Filter):
    """Remove the credential from httpx's request log line."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 - never let a log record break a request
            return True
        if "api_key=" in message:
            record.msg = _API_KEY_IN_URL.sub(r"\1[redacted]", message)
            record.args = None
        return True


@contextmanager
def _redacted_request_log() -> Iterator[None]:
    """Keep the credential out of logs while a request runs.

    SerpApi takes the key in the query string, and httpx logs every request URL
    at INFO. The filter is removed again as soon as the request ends.
    """
    httpx_logger = logging.getLogger("httpx")
    redact = _RedactApiKey()
    httpx_logger.addFilter(redact)
    try:
        yield
    finally:
        httpx_logger.removeFilter(redact)


def _safe_api_error(value: Any, api_key: str) -> str:
    """Return a bounded API error without ever echoing the credential."""
    message = str(value or "Unknown SerpApi error").replace(api_key, "[redacted]")
    return message[:500]


def _response_api_error(response: httpx.Response, api_key: str) -> str | None:
    """Read a safe error message from a SerpApi JSON response."""
    try:
        payload = response.json()
    except ValueError:
        return None
    if not isinstance(payload, dict) or not payload.get("error"):
        return None
    return _safe_api_error(payload["error"], api_key)


def _redact_response(value: Any, api_key: str) -> Any:
    """Remove the credential from any response text before returning it to QwenPaw."""
    if isinstance(value, str):
        return value.replace(api_key, "[redacted]")
    if isinstance(value, list):
        return [_redact_response(item, api_key) for item in value]
    if isinstance(value, dict):
        return {key: _redact_response(item, api_key) for key, item in value.items()}
    return value


def _query_value(value: Any) -> Any:
    """Send a list or object as JSON text.

    SerpApi reads structured parameters, such as Google Flights'
    `multi_city_json`, as a JSON string. A model often passes the list itself.
    """
    if isinstance(value, (dict, list)):
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    return value


def call_serpapi(
    engine: str, params: Mapping[str, Any], *, api_key: str
) -> dict[str, Any] | str:
    """Call one SerpApi engine and return Markdown by default or decoded JSON."""
    if not api_key:
        raise SerpApiError(MISSING_API_KEY)

    request_params = {
        key: _query_value(value)
        for key, value in params.items()
        if key not in {"api_key", "engine"} and value is not None and value != ""
    }
    output = str(request_params.get("output") or "md").strip().lower()
    if output not in {"json", "md"}:
        raise SerpApiError("output must be 'md' or 'json'")
    request_params.update({"engine": engine, "api_key": api_key, "output": output})

    try:
        with _redacted_request_log():
            response = httpx.get(
                ENDPOINT,
                params=request_params,
                headers={
                    "Accept": "text/markdown" if output == "md" else "application/json",
                },
                timeout=EXTRACT_TIMEOUT_SECONDS if engine == "extract" else TIMEOUT_SECONDS,
            )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        logger.warning("SerpApi returned HTTP %d", status)
        if status == 401:
            message = "SerpApi rejected the API key"
        elif status == 429:
            message = "SerpApi quota exhausted; try again later"
        elif status >= 500:
            message = f"SerpApi upstream error (HTTP {status}); try again shortly"
        elif 400 <= status < 500:
            message = _response_api_error(exc.response, api_key) or (
                f"SerpApi request failed (HTTP {status})"
            )
        else:
            message = f"SerpApi request failed (HTTP {status})"
        raise SerpApiError(message) from None
    except httpx.RequestError as exc:
        logger.warning("SerpApi request failed (%s)", type(exc).__name__)
        raise SerpApiError("Could not reach SerpApi; try again shortly") from None

    if output == "md" and "application/json" not in response.headers.get("content-type", ""):
        markdown = response.text.replace(api_key, "[redacted]").strip()
        if not markdown:
            raise SerpApiError("SerpApi returned an empty Markdown response")
        error = response_error(markdown) if engine != "extract" else None
        if error:
            raise SerpApiError(_safe_api_error(error, api_key))
        return markdown

    try:
        payload = _redact_response(response.json(), api_key)
    except ValueError:
        response_name = "Markdown" if output == "md" else "JSON"
        logger.warning("SerpApi returned malformed %s", response_name)
        raise SerpApiError(f"SerpApi returned malformed {response_name}") from None

    if not isinstance(payload, dict):
        raise SerpApiError("SerpApi returned an unexpected response")

    if payload.get("error"):
        raise SerpApiError(_safe_api_error(payload["error"], api_key))

    if output == "md":
        raise SerpApiError("SerpApi returned an unexpected Markdown response")

    return payload
