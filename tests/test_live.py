"""Live smoke tests. Run with STRAPLY_API_KEY set; skipped otherwise."""
from __future__ import annotations

import os

import pytest

from straply import AuthenticationError, NotFoundError, APIError, Straply

pytestmark = pytest.mark.skipif(not os.environ.get("STRAPLY_API_KEY"), reason="needs STRAPLY_API_KEY")


def test_search_get_lookup():
    c = Straply()
    page = c.properties.search(zip_code="78704", status="forSale", limit=2)
    assert page["meta"]["total"] > 0 and page["data"]
    home = c.properties.get(page["data"][0]["id"])
    assert home["id"] == page["data"][0]["id"]
    addr = home["address"]
    found = c.properties.lookup(addr["streetAddress"], zip_code=addr["zipCode"])
    assert found["id"]


def test_market_and_changes():
    c = Straply()
    assert c.markets.get("78704")["zip"] == "78704"
    assert "changes" in c.changes.list(zip="78704", days=1, limit=1)
    assert "total" in c.changes.summary(1)


def test_errors():
    c = Straply()
    with pytest.raises(NotFoundError):
        c.properties.get("stp_doesnotexist")
    with pytest.raises(APIError) as e:
        c.properties.search(status="offMarket")
    assert e.value.code == "geographic_filter_required"
    with pytest.raises(AuthenticationError):
        Straply(api_key="bad").markets.get("78704")
