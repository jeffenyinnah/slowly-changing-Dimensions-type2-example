import json
import duckdb
from pathlib import Path

DB_PATH = "../data/ecommerce.duckdb"
DATA_DIR = Path("../data")

con = duckdb.connect(DB_PATH)
print("\nConnected to database.")

# ── Create tables ─────────────────────────────────────────────────────────────
con.execute("DROP TABLE IF EXISTS fact_purchases")
con.execute("DROP TABLE IF EXISTS dim_addresses")
con.execute("DROP TABLE IF EXISTS dim_prices")
con.execute("DROP TABLE IF EXISTS dim_customers")
con.execute("DROP TABLE IF EXISTS dim_products")

con.execute("""
    CREATE TABLE dim_customers (
        customer_id INTEGER PRIMARY KEY,
        name VARCHAR,
        email VARCHAR,
        created_at TIMESTAMP
    )
""")

con.execute("""
    CREATE TABLE dim_products (
        product_id   INTEGER PRIMARY KEY,
        name         VARCHAR,
        category     VARCHAR,
        created_at   TIMESTAMP
    )
""")

# SCD2 table: one row per ADDRESS VERSION per customer
con.execute("""
    CREATE TABLE dim_addresses (
        address_id   INTEGER PRIMARY KEY,
        customer_id  INTEGER,
        street       VARCHAR,
        city         VARCHAR,
        state        VARCHAR,
        postcode     VARCHAR,
        valid_from   TIMESTAMP NOT NULL,
        valid_to     TIMESTAMP           -- NULL means "currently active"
    )
""")

# SCD2 table: one row per PRICE VERSION per product
con.execute("""
    CREATE TABLE dim_prices (
        price_id   INTEGER PRIMARY KEY,
        product_id   INTEGER,
        price DECIMAL(10,2),
        reason VARCHAR,
        valid_from   TIMESTAMP NOT NULL,
        valid_to   TIMESTAMP
    )
""")

con.execute("""
    CREATE TABLE fact_purchases (
        purchase_id   INTEGER PRIMARY KEY,
        customer_id   INTEGER,
        product_id   INTEGER,
        quantity   INTEGER,
        purchased_at   TIMESTAMP
    )
 """)

print("Tables created.")

# ── Load static tables ────────────────────────────────────────────────────────
customers = json.loads((DATA_DIR / "customers.json").read_text())
con.executemany(
    "INSERT INTO dim_customers VALUES (?, ?, ?, ?)",
    [(c["customer_id"], c["name"], c["email"], c["created_at"]) for c in customers]
)
print(f"  ✓ dim_customers   — {len(customers)} rows")

products = json.loads((DATA_DIR / "products.json").read_text())
con.executemany(
    "INSERT INTO dim_products VALUES (?, ?, ?, ?)",
    [(p["product_id"], p["name"], p["category"], p["created_at"]) for p in products]
)
print(f"  ✓ dim_products    — {len(products)} rows")

# ── Build SCD2 address dimension ──────────────────────────────────────────────
# The KEY CONCEPT: for each customer, sort their address events by date.
# Each event's valid_to = the NEXT event's valid_from.
# The LAST event's valid_to = NULL (still active).

address_events = json.loads((DATA_DIR / "address_events.json").read_text())
# Sort all events by customer, then by date

from itertools import groupby
address_events.sort(key=lambda x: (x["customer_id"], x["changed_at"]))

scd2_addresses = []
row_id = 1

for cid, events in groupby(address_events, key=lambda x: x["customer_id"]):
    events = list(events)
    for i, ev in enumerate(events):
        valid_from = ev["changed_at"]
        # If there's a next event for this customer, that's when this one expires
        valid_to = events[i + 1]["changed_at"] if i + 1 < len(events) else None
        scd2_addresses.append((
            row_id,
            ev["customer_id"],
            ev["street"], ev["city"], ev["state"], ev["postcode"],
            valid_from,
            valid_to,
        ))
        row_id += 1

con.executemany(
    "INSERT INTO dim_addresses VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    scd2_addresses
)
print(f"  ✓ dim_addresses   — {len(scd2_addresses)} rows  (SCD2)")


# ── Build SCD2 price dimension ────────────────────────────────────────────────
price_events = json.loads((DATA_DIR / "prices.json").read_text())
price_events.sort(key=lambda x: (x["product_id"], x["changed_at"]))

scd2_prices = []
row_id = 1

for pid, events in groupby(price_events, key=lambda x: x["product_id"]):
    events = list(events)
    for i, ev in enumerate(events):
        valid_from = ev["changed_at"]
        valid_to = events[i + 1]["changed_at"] if i + 1 < len(events) else None
        scd2_prices.append((
            row_id,
            ev["product_id"],
            ev["price"],
            ev["reason"],
            valid_from,
            valid_to,
        ))
        row_id += 1

con.executemany(
    "INSERT INTO dim_prices VALUES (?, ?, ?, ?, ?, ?)",
    scd2_prices
)
print(f"  ✓ dim_prices      — {len(scd2_prices)} rows  (SCD2)")


# ── Load purchases ────────────────────────────────────────────────────────────
purchases = json.loads((DATA_DIR / "purchases.json").read_text())
con.executemany(
    "INSERT INTO fact_purchases VALUES (?, ?, ?, ?, ?)",
    [(p["purchase_id"], p["customer_id"], p["product_id"], p["quantity"], p["purchased_at"]) for p in purchases]
)
print(f"  ✓ fact_purchases  — {len(purchases)} rows")

# ── Quick sanity check ────────────────────────────────────────────────────────
print("\nSanity check — one product's full price history:")
result = con.execute("""
    SELECT p.name, dp.price, dp.reason, dp.valid_from, dp.valid_to
    FROM   dim_prices dp
    JOIN   dim_products p USING (product_id)
    WHERE  dp.product_id = 1
    ORDER  BY dp.valid_from
""").fetchall()

for row in result:
    name, price, reason, vf, vt = row
    vt_str = str(vt)[:10] if vt else "present"
    print(f"  ${price:>7.2f}  [{str(vf)[:10]} → {vt_str}]  ({reason})")

print("\nDatabase ready at:", DB_PATH)
con.close()