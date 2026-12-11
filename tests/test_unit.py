from __future__ import annotations

import httpx
import pytest

from straply import NotFoundError, RateLimitError, Straply
from straply._client import _camel, _params


def test_camel():
    assert _camel("zip_code") == "zipCode"
    assert _camel("zipCode") == "zipCode"
    assert _params({"min_beds": 3, "x": None, "flag": True}) == {"minBeds": 3, "flag": "true"}


def _client(handler):
    return Straply(api_key="k", http_client=httpx.Client(transport=httpx.MockTransport(handler)), max_retries=1)


def test_auth_header_and_unwrap():
    def h(req):
        assert req.headers["authorization"] == "Bearer k"
        return httpx.Response(200, json={"data": {"id": "stp_x"}})
    assert _client(h).properties.get("stp_x") == {"id": "stp_x"}


def test_error_mapping():
    def h(req):
        return httpx.Response(404, json={"error": {"code": "not_found", "message": "nope", "status": 404}})
    with pytest.raises(NotFoundError) as e:
        _client(h).markets.get("00000")
    assert e.value.code == "not_found"


def test_retry_then_raise_429():
    calls = []
    def h(req):
        calls.append(1)
        return httpx.Response(429, headers={"Retry-After": "0"}, json={"error": {"code": "rate_limited", "message": "slow"}})
    with pytest.raises(RateLimitError):
        _client(h).markets.get("78704")
    assert len(calls) == 2
