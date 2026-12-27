
from pathlib import Path
import sqlite3
import pandas as pd
import numpy as np
import time

# SQLite rounds half away from zero, while pandas uses
# round-to-even. Exact half values can differ by 0.01.
# Therefore comparisons use tolerance 0.01 + 1e-9.

BASE = Path("/content/Airtel_Capstone")
DB_PATH = BASE / "data" / "care.db"
OUTPUT_DIR = BASE / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA foreign_keys = ON")

# Load database tables
plans = pd.read_sql_query("SELECT * FROM plans", conn)
subscribers = pd.read_sql_query("SELECT * FROM subscribers", conn)
agents = pd.read_sql_query("SELECT * FROM agents", conn)
tickets = pd.read_sql_query("SELECT * FROM tickets", conn)
usage = pd.read_sql_query("SELECT * FROM monthly_usage", conn)

# Load SQLite query outputs
def load_sql(name):
    return pd.read_csv(OUTPUT_DIR / f"{name}.csv")

q02_sql = load_sql("q02_plan_summary")
q03_sql = load_sql("q03_plan_leftjoin")
q05_sql = load_sql("q05_set_operations")
q07_sql = load_sql("q07_top_per_city")
q08_sql = load_sql("q08_usage_trend")

print("Database tables loaded.")
print("Subscribers:", len(subscribers))
print("Tickets:", len(tickets))
print("Monthly usage:", len(usage))
print("SQLite query outputs loaded.")

conn.close()
