# Ecommerce-scd-pipeline

This data engineering project objective is to demonstrate/track Changes over time (in this ecommerce data) using the SCD Type 2 technique.
Tracking these changes will help us answer some questions like *"what was the price of item X on June 12th?"* or 
*"where did user Y live when they made this purchase?"*

Built with Python, Faker, and DuckDB. No cloud, no Docker, no servers.

## What it does
E-commerce data changes constantly — prices drop for promotions, customers move house(change of address). Most pipelines just overwrite old
data and lose that history. This project uses **SCD Type 2** (Slowly Changing Dimensions) to keep every version with timestamps, so you can query any point in time.

## Stack
 
- Python + Faker = To generate realistic synthetic data 
- DuckDB = Local SQL database, single file, zero config
- Plain SQL = Point-in-time queries using `valid_from` & `valid_to`

## Getting Started
```bash
pip install faker duckdb
```
Then run the following python scripts in this order:
```bash
python3 scripts/generate_data.py
python3 scripts/load_to_duckdb.py
python3 scripts/point_in_time_queries.py
```

## The core idea
 
Each price change or address change doesn't overwrite the old row — it creates a new one, and closes the old one with a
`valid_to` timestamp.
```
product_id | price  | valid_from  | valid_to
-------------------------------------------------
42         | 29.99  | 2024-01-01  | 2024-02-14
42         | 19.99  | 2024-02-14  | 2024-04-01   ← promo
42         | 24.99  | 2024-04-01  | NULL          ← current
```
## What's generated
 
- 20 customers, ~40% of whom move once or twice
- 30 products, each with 2–5 price changes
- 200 purchases spread across a 6-month window
- Full audit trail with reasons (promotion, markup, restock, etc.)

## Some Pictures
![Tables Created in Duckdb](img/tables.png "Tables Created in Duckdb")
![Questions and answer](img/q4.png "Questions and Answers")
