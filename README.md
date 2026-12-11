# straply

Python client for the [Straply](https://straply.com) API: daily-fresh data on 140M+ U.S. homes
(50 states + DC). Listings, sale and price history, rents, value and rent estimates, ZIP-level
market stats and a daily change feed.

```bash
pip install straply
```

## Use it to

- **Value a home**: get the value estimate, rent estimate, last sale and full price history for an address
- **Pull comps**: search recently sold homes within a radius of a property, filtered by beds, size and year built
- **Find listings**: homes for sale, pending, coming soon or for rent in a ZIP, city or radius, with price and size filters
- **Watch a market**: a daily feed of new listings, price cuts and increases, pending, sold and delisted homes in a ZIP or state
- **Size up a ZIP**: market stats such as active listings, median list price and sales in the last 12 months
- **Enrich your records**: match an address to a property with beds, baths, size, year built, lot, parcel number and MLS number

Coverage: 140M+ homes, all 50 states + DC, refreshed daily. Try it free for 7 days: https://straply.com/pricing

## Quickstart

1. Get an API key at [straply.com/dashboard](https://straply.com/dashboard)
   (start a 7-day trial at [straply.com/pricing](https://straply.com/pricing)).
2. Put it in the environment: `export STRAPLY_API_KEY=...`
3. Call the API:

```python
from straply import Straply

client = Straply()  # reads STRAPLY_API_KEY

# Homes for sale in a ZIP, cheapest first
page = client.properties.search(zip_code="78704", status="forSale",
                                min_beds=3, sort="listPrice", order="asc", limit=10)
for home in page["data"]:
    print(home["id"], home["address"]["streetAddress"], home.get("listPrice"))

# One home, full record (price history, estimate, rent, tax, ...)
home = client.properties.get(page["data"][0]["id"])

# Find a home by address (raises NotFoundError if there is no match)
match = client.properties.lookup("2520 Bluebonnet Ln #52", zip_code="78704")

# Market stats for a ZIP
market = client.markets.get("78704")

# What changed yesterday in a ZIP (new listings, price cuts, sales, ...)
changes = client.changes.list(zip="78704", days=1)
```

## Searching

`properties.search()` needs a location: `zip_code`, `city` + `state`, or `latitude` +
`longitude` + `radius` (miles). Market searches (`status` = `forSale`, `pending`, `contingent`,
`comingSoon`, `forRent`, `recentlySold`) also accept `state` on its own.

Other filters: `property_type`, `min_price`, `max_price`, `min_beds`, `max_beds`, `min_baths`,
`min_sqft`, `max_sqft`, `min_year_built`, `confirmed_within_hours`, `sort`, `order`, `limit`,
`offset`. Keyword arguments can be snake_case or the API's camelCase.

Every result page looks like `{"meta": {"total", "limit", "offset", "hasMore"}, "data": [...]}`.
To walk all pages:

```python
for home in client.properties.search_all(city="Boise", state="ID", status="forSale", max_results=500):
    ...
```

## Errors

```python
from straply import APIError, AuthenticationError, NotFoundError, RateLimitError

try:
    client.properties.get("stp_doesnotexist")
except NotFoundError:
    ...
except APIError as e:
    print(e.status, e.code, e.message)
```

429 and 5xx responses are retried twice with backoff (`max_retries=` to change).

## Links

- API docs: https://straply.com/docs
- OpenAPI spec: https://straply.com/openapi.json
- MCP server for AI agents: `https://mcp.straply.com/mcp` ([setup](https://straply.com/mcp))
- Support: hello@straply.com

MIT licensed.
