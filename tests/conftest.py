from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest

Responder = Callable[[str, dict[str, Any]], httpx.Response]


@pytest.fixture
def serpapi_requests(monkeypatch: pytest.MonkeyPatch):
    """Record every SerpApi request and answer it with ``responder``.

    Tests set ``serpapi_requests.responder`` to shape the reply. The default
    answers with an empty JSON result.
    """

    class Recorder(list):
        responder: Responder = staticmethod(
            lambda url, kwargs: httpx.Response(200, json={"organic_results": []})
        )

    recorder = Recorder()

    def fake_get(url: str, **kwargs: Any) -> httpx.Response:
        recorder.append({"url": url, **kwargs})
        response = recorder.responder(url, kwargs)
        response.request = httpx.Request("GET", url, params=kwargs.get("params"))
        return response

    monkeypatch.setattr(httpx, "get", fake_get)
    return recorder
