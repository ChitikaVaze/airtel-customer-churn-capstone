
import os
import sqlite3
import pandas as pd

BASE = "/content/Airtel_Capstone"
DB_PATH = os.path.join(BASE, "data", "care.db")
SCHEMA_PATH = os.path.join(BASE, "schema.sql")

FILES = {
    "plans": "data/plans.csv",
    "agents": "data/agents.csv",
    "subscribers": "data/clean/subscribers.csv",
    "tickets": "data/clean/tickets.csv",
    "monthly_usage": "data/clean/monthly_usage.csv"
}

ORDER = ["plans", "agents", "subscribers", "tickets", "monthly_usage"]

LOAD_COLUMNS = {
    "plans": [
        "plan_id", "plan_name", "line",
        "monthly_price_inr", "data_cap_gb"
    ],
    "agents": [
        "agent_id", "agent_name", "city",
        "hours_before", "hours_after"
    ],
    "subscribers": [
        "subscriber_id", "name", "phone", "city",
        "plan_id", "contract", "tenure_months",
        "monthly_charges_inr", "support_calls_30d",
        "autopay", "signup_date", "cancellation_reason",
        "retention_offer_declined", "churned"
    ],
    "tickets": [
        "ticket_id", "subscriber_id", "created_at",
        "category", "channel", "priority", "city",
        "agent_id", "resolution_hours", "text"
    ],
    "monthly_usage": [
        "subscriber_id", "month", "data_gb"
    ]
}

def main():

    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema = f.read()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        conn.executescript(schema)

        for table in ORDER:

            path = os.path.join(BASE, FILES[table])

            if table == "subscribers":
                df = pd.read_csv(path, dtype={"phone": str})
            else:
                df = pd.read_csv(path)

            required = LOAD_COLUMNS[table]

            missing = [col for col in required if col not in df.columns]
            if missing:
                raise ValueError(
                    f"{table}: Missing required columns: {missing}"
                )

            # Keep only official database columns
            df = df[required].copy()

            if table == "subscribers":
                df["autopay"] = df["autopay"].map({
                    "Yes": 1,
                    "No": 0,
                    1: 1,
                    0: 0
                })

                if df["autopay"].isna().any():
                    raise ValueError("Invalid autopay values found")

            df.to_sql(
                table,
                conn,
                if_exists="append",
                index=False
            )

            print(f"{table} loaded: {len(df)} rows")

        fk_status = conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]

        print("Foreign keys enabled:", fk_status)

        counts = []

        for table in ORDER:
            count = conn.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]

            counts.append({
                "table": table,
                "rows": count
            })

        counts_df = pd.DataFrame(counts)

        output_path = os.path.join(
            BASE, "outputs", "db_counts.csv"
        )

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        counts_df.to_csv(output_path, index=False)

        print("\nDatabase created:", DB_PATH)
        print("\nDatabase counts:")
        print(counts_df.to_string(index=False))
        print("\nCounts saved:", output_path)

    finally:
        conn.close()

if __name__ == "__main__":
    main()
