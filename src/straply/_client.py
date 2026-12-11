from __future__ import annotations

import os
import time
from typing import Any, Dict, Iterator, Optional

import httpx

from ._errors import APIError, AuthenticationError, NotFoundError, RateLimitError, StraplyError
from ._version import __version__

DEFAULT_BASE_URL = "https://api.straply.com"


def _camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(p[:1].upper() + p[1:] for p in rest)


def _params(kwargs: Dict[str, Any], camel: bool = True) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in kwargs.items():
        if v is None:
            continue
        if isinstance(v, bool):
            v = "true" if v else "false"
        out[_camel(k) if camel else k] = v
    return out


def _unwrap(body: Any) -> Any:
    if isinstance(body, dict) and set(body) == {"data"}:
        return body["data"]
    return body


class Straply:
    """Client for the Straply real estate data API (140M+ U.S. homes, refreshed daily).

    >>> from straply import Straply
    >>> client = Straply()  # reads STRAPLY_API_KEY
    >>> client.properties.search(zip_code="90210", status="forSale", limit=5)

    Keyword arguments may be snake_case (``zip_code``) or the API's camelCase
    (``zipCode``); both are sent as camelCase.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 2,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self.api_key = api_key or os.environ.get("STRAPLY_API_KEY")
        self.base_url = (base_url or os.environ.get("STRAPLY_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.max_retries = max_retries
        headers = {"User-Agent": f"straply-python/{__version__}", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        self._http = http_client or httpx.Client(timeout=timeout)
        self._headers = headers
        self.properties = Properties(self)
        self.markets = Markets(self)
        self.changes = Changes(self)

    # -- plumbing -------------------------------------------------------
    def request(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """GET ``path`` and return the decoded JSON, raising APIError subclasses on failure."""
        url = self.base_url + path
        attempt = 0
        while True:
            try:
                resp = self._http.get(url, params=params, headers=self._headers)
            except httpx.TransportError as exc:
                if attempt < self.max_retries:
                    attempt += 1
                    time.sleep(0.5 * 2 ** attempt)
                    continue
                raise StraplyError(f"network error calling {url}: {exc}") from exc
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                attempt += 1
                retry_after = resp.headers.get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after else 0.5 * 2 ** attempt
                except ValueError:
                    delay = 0.5 * 2 ** attempt
                time.sleep(min(delay, 30))
                continue
            return self._handle(resp)

    def _handle(self, resp: httpx.Response) -> Any:
        try:
            body = resp.json()
        except ValueError:
            body = None
        if resp.status_code < 400:
            return body
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict):
            code, message = err.get("code"), err.get("message") or resp.reason_phrase
        else:
            code, message = None, (err if isinstance(err, str) else resp.text[:300] or resp.reason_phrase)
        cls = APIError
        kwargs: Dict[str, Any] = {}
        if resp.status_code in (401, 403):
            cls = AuthenticationError
        elif resp.status_code == 404:
            cls = NotFoundError
        elif resp.status_code == 429:
            cls = RateLimitError
            ra = resp.headers.get("Retry-After")
            kwargs["retry_after"] = float(ra) if ra and ra.replace(".", "", 1).isdigit() else None
        raise cls(resp.status_code, code, message, body, **kwargs)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "Straply":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


class Properties:
    def __init__(self, client: Straply) -> None:
        self._c = client

    def search(self, **filters: Any) -> Dict[str, Any]:
        """Search homes. Returns ``{"meta": {total, limit, offset, hasMore}, "data": [...]}``.

        Needs a location: ``zip_code``, ``city`` + ``state``, or ``latitude`` +
        ``longitude`` + ``radius`` (miles). Market searches (``status`` =
        forSale, pending, contingent, comingSoon, forRent, recentlySold) also
        accept ``state`` alone. Other filters: property_type, min_price,
        max_price, min_beds, max_beds, min_baths, min_sqft, max_sqft,
        min_year_built, confirmed_within_hours, sort, order, limit, offset.
        """
        return self._c.request("/v1/properties", _params(filters))

    def search_all(self, *, page_size: int = 100, max_results: Optional[int] = None, **filters: Any) -> Iterator[Dict[str, Any]]:
        """Iterate every matching home, following ``offset`` pagination."""
        offset, seen = int(filters.pop("offset", 0) or 0), 0
        while True:
            page = self.search(limit=page_size, offset=offset, **filters)
            rows = page.get("data") or []
            for row in rows:
                yield row
                seen += 1
                if max_results is not None and seen >= max_results:
                    return
            if not rows or not (page.get("meta") or {}).get("hasMore"):
                return
            offset += len(rows)

    def get(self, property_id: str) -> Dict[str, Any]:
        """Full record for one home by its Straply id (``stp_...``): price and tax history,
        value estimate, rent, listing details. Returns the record itself (the API's ``data``)."""
        return _unwrap(self._c.request(f"/v1/properties/{property_id}"))

    def lookup(self, street_address: str, *, city: Optional[str] = None, state: Optional[str] = None,
               zip_code: Optional[str] = None) -> Dict[str, Any]:
        """Find a home by street address. Give ``zip_code`` or ``city`` + ``state``."""
        return _unwrap(self._c.request("/v1/properties/lookup", _params(
            {"street_address": street_address, "city": city, "state": state, "zip_code": zip_code})))


class Markets:
    def __init__(self, client: Straply) -> None:
        self._c = client

    def get(self, zip_code: str) -> Dict[str, Any]:
        """Market statistics for a 5-digit ZIP code."""
        return self._c.request(f"/v1/markets/{zip_code}")


class Changes:
    """The daily change feed: new listings, price changes, status changes, sales."""

    def __init__(self, client: Straply) -> None:
        self._c = client

    def list(self, **filters: Any) -> Dict[str, Any]:
        """Recent changes. Filters: days, hours, zip, state, change_type, include, limit, offset."""
        return self._c.request("/golden/changes", _params(filters, camel=False))

    def summary(self, days: int = 1) -> Dict[str, Any]:
        """Counts of each change type over the last ``days`` days."""
        return self._c.request("/golden/changes/summary", {"days": days})
