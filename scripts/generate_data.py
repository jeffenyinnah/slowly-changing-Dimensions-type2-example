import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from faker import Faker

fake = Faker()
random.seed(42)
Faker.seed(42)

#config
NUM_CUSTOMERS = 20
NUM_PRODUCTS = 20
NUM_PURCHASES = 200
START_DATE = datetime(2025, 1, 1)
END_DATE = datetime(2025, 6, 30)
OUTPUT_DIR = "../data"
DATA_DIR  = Path("data")


# ── Helpers ───────────────────────────────────────────────────────────────────
def random_date(start: datetime, end: datetime) -> datetime:
    delta = end - start
    seconds = int(delta.total_seconds())
    if seconds <= 0:
        return end
    return start + timedelta(seconds=random.randint(0, seconds))

def random_prices(base: float, pct_change: float= 0.3) -> float:
    multiplier = 1 + random.uniform(-pct_change, pct_change)
    return round(base * multiplier, 2)

# customers (initial snapshots)
customers = []
for i in range (1, NUM_CUSTOMERS + 1):
    customers.append({
        "customer_id": i,
        "name": fake.name(),
        "email": fake.email(),
        "created_at": START_DATE.isoformat(),
    })

# Products (initial snapshots)
CATEGORIES = ["Electronics", "Clothing", "Books", "Home & Garden", "Sports"]
products = []
for i in range(1, NUM_PRODUCTS + 1):
    products.append({
        "product_id": i,
        "name": fake.catch_phrase(),
        "category": random.choice(CATEGORIES),
        "created_at": START_DATE.isoformat(),
    })

# ── 3. Address history (SCD2 events) ─────────────────────────────────────────
# Every customer starts with one address at START_DATE.
# ~40% of customers move once or twice during the period.

address_events = []
event_id = 1

for c in customers:
    cid = c["customer_id"]
    current_date = START_DATE

    #initial address
    address_events.append({
        "event_id": event_id,
        "customer_id": cid,
        "street": fake.street_address(),
        "city": fake.city(),
        "state": fake.state(),
        "postcode": fake.postcode(),
        "changed_at": current_date.isoformat(),
    })
    event_id += 1

    # maybe move once or twice
    num_moves = random.choices([0,1,2], weights=[60,30,10])[0]
    for _ in range(num_moves):
        current_date = random_date(current_date + timedelta(days=30), END_DATE)
        address_events.append({
            "event_id": event_id,
            "customer_id": cid,
            "street": fake.street_address(),
            "city": fake.city(),
            "state": fake.state(),
            "postcode": fake.postcode(),
            "changed_at": current_date.isoformat(),
        })
        event_id += 1

# ── 4. Price history (SCD2 events) ───────────────────────────────────────────
# Every product starts with a base price at START_DATE.
# Prices change 2-5 times during the period (promotions, markups).
price_events = []
event_id = 1

for p in products:
    pid = p["product_id"]
    current_price = round(random.uniform(5.0, 500.0),2)
    current_date = START_DATE
    price_events.append({
        "event_id": event_id,
        "product_id": pid,
        "price": current_price,
        "reason": "Initial listing",
        "changed_at": current_date.isoformat(),
    })
    event_id += 1

    #price changes throughout the period
    num_changes = random.randint(2,5)
    for _ in range(num_changes):
        current_date = random_date(current_date + timedelta(days=7), END_DATE)
        current_price = random_prices(current_price)
        reason        = random.choice(["promotion", "markup", "seasonal sale", "restock", "competitor match"])
        price_events.append({
            "event_id": event_id,
            "product_id": pid,
            "price": current_price,
            "reason": reason,
            "changed_at": current_date.isoformat(),
        })
        event_id += 1

# ── 5. Purchases ──────────────────────────────────────────────────────────────
purchases = []
for i in range(1, NUM_PURCHASES + 1):
    purchased_at = random_date(START_DATE, END_DATE)
    purchases.append({
        "purchase_id":  i,
        "customer_id":  random.randint(1, NUM_CUSTOMERS),
        "product_id":   random.randint(1, NUM_PRODUCTS),
        "quantity":     random.randint(1, 5),
        "purchased_at": purchased_at.isoformat(),
    })

# ── Write to JSON files ────────────────────────────────────────────────────────
datasets = {
    "customers": customers,
    "products": products,
    "address_events": address_events,
    "purchases": purchases,
    "prices": price_events,
}

for name, data in datasets.items():
    path = f"{OUTPUT_DIR}/{name}.json"
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"  ✓ {path:40s} — {len(data):>4} records")

print("\nDone! Raw event data written to ./data/")
print("\nQuick summary:")
print(f"  Customers        : {len(customers)}")
print(f"  Products         : {len(products)}")
print(f"  Address events   : {len(address_events)}  (includes moves)")
print(f"  Price events     : {len(price_events)}  (includes changes)")
print(f"  Purchases        : {len(purchases)}")
