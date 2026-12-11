"""Run: STRAPLY_API_KEY=... python examples/quickstart.py 78704"""
import sys

from straply import Straply

zip_code = sys.argv[1] if len(sys.argv) > 1 else "78704"
client = Straply()

market = client.markets.get(zip_code)
print(f"ZIP {zip_code}: {market['for_sale']} for sale, {market['sales_last_12_months']} sales in 12 months")

page = client.properties.search(zip_code=zip_code, status="forSale", sort="listPrice", order="asc", limit=5)
for home in page["data"]:
    a = home["address"]
    print(f"  {home['listPrice']:>12,}  {home.get('bedroomsTotal')}bd  {a['streetAddress']}, {a['city']}")

changes = client.changes.list(zip=zip_code, days=1, limit=5)
print(f"{changes['count']} changes in the last day")
