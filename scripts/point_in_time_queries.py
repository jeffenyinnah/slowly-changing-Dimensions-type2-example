"""
Answering historical questions.
  - valid_to IS NULL = the row is still current
  - We use >= on valid_from and < on valid_to to avoid double-counting
    on the exact moment of a change.
"""

import duckdb
from datetime import date
import pandas as pd

con = duckdb.connect("../data/ecommerce.duckdb")


def separator(title: str):
    print(f"\n{'─' * 60}")
    print(f"  {title}")
    print('─' * 60)


# ─────────────────────────────────────────────────────────────────────────────
# QUERY 1: What was the price of a specific product on a given date?
# ─────────────────────────────────────────────────────────────────────────────
separator("Question 1 — Price of product 1 on March 15, 2024")

result = con.execute("""
    SELECT
        p.product_id,
        p.name                        AS product_name,
        dp.price,
        dp.reason,
        dp.valid_from,
        dp.valid_to
    FROM   dim_products p
    JOIN   dim_prices dp ON dp.product_id = p.product_id
    WHERE  p.product_id = 1
    AND    '2024-03-15' >= dp.valid_from
    AND    ('2024-03-15' < dp.valid_to  OR dp.valid_to IS NULL)
""").fetchall()

for row in result:
    pid, name, price, reason, vf, vt = row
    print(f"  Product : {name}")
    print(f"  Price   : ${price:.2f}  (reason: {reason})")
    print(f"  Valid   : {str(vf)[:10]} → {str(vt)[:10] if vt else 'present'}")


# ─────────────────────────────────────────────────────────────────────────────
# QUERY 2: Where did a customer live at the time of a specific purchase?
# ─────────────────────────────────────────────────────────────────────────────
separator("Q2 — Address of customer at time of purchase #50")

result = con.execute("""
    SELECT
        c.name                        AS customer_name,
        fp.purchased_at,
        da.street,
        da.city,
        da.state,
        da.postcode,
        da.valid_from,
        da.valid_to
    FROM   fact_purchases fp
    JOIN   dim_customers  c  ON c.customer_id  = fp.customer_id
    JOIN   dim_addresses  da ON da.customer_id = fp.customer_id
    AND    fp.purchased_at >= da.valid_from
    AND    (fp.purchased_at  < da.valid_to   OR da.valid_to IS NULL)
    WHERE  fp.purchase_id = 50
""").fetchall()

for row in result:
    name, purchased_at, street, city, state, postcode, vf, vt = row
    print(f"  Customer    : {name}")
    print(f"  Purchased at: {str(purchased_at)[:10]}")
    print(f"  Address     : {street}, {city}, {state} {postcode}")
    print(f"  Address valid: {str(vf)[:10]} → {str(vt)[:10] if vt else 'present'}")


# ─────────────────────────────────────────────────────────────────────────────
# QUERY 3: For each purchase, show EXACTLY what the price was at the time.
#          (Not the current price — the historical price!)
# ─────────────────────────────────────────────────────────────────────────────
separator("Q3 — First 10 purchases with their historical prices")

result = con.execute("""
    SELECT
        fp.purchase_id,
        c.name                            AS customer,
        pr.name                           AS product,
        fp.quantity,
        dp.price                          AS price_at_purchase,
        fp.purchased_at,
        ROUND(fp.quantity * dp.price, 2)  AS line_total
    FROM   fact_purchases fp
    JOIN   dim_customers c  ON c.customer_id  = fp.customer_id
    JOIN   dim_products  pr ON pr.product_id  = fp.product_id
    JOIN   dim_prices    dp ON dp.product_id  = fp.product_id
    AND    fp.purchased_at >= dp.valid_from
    AND    (fp.purchased_at  < dp.valid_to   OR dp.valid_to IS NULL)
    ORDER  BY fp.purchase_id
    LIMIT  10
""").fetchall()

print(f"  {'ID':>3}  {'Customer':<22} {'Product':<30} {'Qty':>3}  {'Price':>8}  {'Total':>8}")
print(f"  {'─'*3}  {'─'*22} {'─'*30} {'─'*3}  {'─'*8}  {'─'*8}")
for row in result:
    pid, customer, product, qty, price, purchased_at, total = row
    print(f"  {pid:>3}  {customer:<22} {product[:30]:<30} {qty:>3}  ${price:>7.2f}  ${total:>7.2f}")


# ─────────────────────────────────────────────────────────────────────────────
# QUERY 4: Customers who moved — show both old and new address
# ─────────────────────────────────────────────────────────────────────────────
separator("Q4 — Customers who moved (have more than one address)")

result = con.execute("""
    SELECT
        c.name,
        COUNT(da.address_id) AS address_count,
        MIN(da.valid_from)   AS first_address_date,
        MAX(da.valid_from)   AS latest_address_date
    FROM   dim_customers c
    JOIN   dim_addresses da ON da.customer_id = c.customer_id
    GROUP  BY c.customer_id, c.name
    HAVING COUNT(da.address_id) > 1
    ORDER  BY address_count DESC
""").fetchall()

for row in result:
    name, count, first, latest = row
    print(f"  {name:<28}  moved {count-1}x  (first: {str(first)[:10]}, latest: {str(latest)[:10]})")


# ─────────────────────────────────────────────────────────────────────────────
# QUERY 5: Price change audit for a product — full history
# ─────────────────────────────────────────────────────────────────────────────
separator("Q5 — Full price audit trail for product 5")

result = con.execute("""
    SELECT
        pr.name,
        dp.price,
        dp.reason,
        dp.valid_from,
        dp.valid_to,
        LAG(dp.price) OVER (ORDER BY dp.valid_from)  AS prev_price
    FROM   dim_prices dp
    JOIN   dim_products pr ON pr.product_id = dp.product_id
    WHERE  dp.product_id = 5
    ORDER  BY dp.valid_from
""").fetchall()

for row in result:
    name, price, reason, vf, vt, prev = row
    change = ""
    if prev is not None:
        diff = price - prev
        change = f"  ({'▲' if diff > 0 else '▼'} {abs(diff):.2f} from ${prev:.2f})"
    vt_str = str(vt)[:10] if vt else "present "
    print(f"  ${price:>7.2f}  [{str(vf)[:10]} → {vt_str}]  {reason}{change}")

print("\n\nAll queries complete.")

con.execute(""" 
SELECT price FROM dim_prices
WHERE  product_id = 42
AND    '2024-03-15' >= valid_from
AND    ('2024-03-15' < valid_to  OR valid_to IS NULL)
""").fetchall()

con.close()
