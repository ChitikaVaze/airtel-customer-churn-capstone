
import ast
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
CLEAN = ROOT / "data" / "clean"
OUT.mkdir(exist_ok=True)

# 1. Load source files
extractions = pd.read_csv(OUT / "extraction_results.csv")
tickets = pd.read_csv(CLEAN / "tickets.csv")
scores = pd.read_csv(OUT / "churn_scores.csv")
subscribers = pd.read_csv(CLEAN / "subscribers.csv")

# 2. Keep accepted extraction records
if "status" in extractions.columns:
    accepted = extractions[
        extractions["status"].astype(str).str.lower().eq("accepted")
    ].copy()
elif "accepted" in extractions.columns:
    accepted = extractions[
        extractions["accepted"].astype(str).str.lower().isin(["true", "1"])
    ].copy()
else:
    raise ValueError("Could not find the extraction acceptance-status column.")

# 3. Parse extracted result dictionaries
def parse_result(value):
    if isinstance(value, dict):
        return value
    if pd.isna(value):
        return {}
    return ast.literal_eval(str(value))

parsed = accepted["result"].apply(parse_result).apply(pd.Series)

for field in ["issue_type", "urgency"]:
    if field not in accepted.columns:
        accepted[field] = parsed[field] if field in parsed.columns else None
    elif field in parsed.columns:
        accepted[field] = accepted[field].fillna(parsed[field])

# 4. Attach subscriber and ticket creation details
ticket_data = tickets[["ticket_id", "subscriber_id", "created_at"]].copy()

joined = accepted.merge(
    ticket_data,
    on="ticket_id",
    how="left",
    validate="one_to_one"
)

# 5. Attach churn risk information
score_columns = [
    "subscriber_id", "risk_band", "churn_probability"
]
joined = joined.merge(
    scores[score_columns],
    on="subscriber_id",
    how="left",
    validate="many_to_one"
)

# Attach actual churn outcome
churn_data = subscribers[["subscriber_id", "churned"]].copy()
joined = joined.merge(
    churn_data,
    on="subscriber_id",
    how="left",
    validate="many_to_one"
)

required = [
    "subscriber_id", "created_at", "issue_type",
    "urgency", "risk_band", "churn_probability", "churned"
]
if joined[required].isna().any().any():
    raise ValueError("Missing values found in required joined fields.")

# 6. Build urgency-only queue
urgency_order = {"urgent": 0, "normal": 1, "low": 2}
risk_order = {"High": 0, "Medium": 1, "Low": 2}

joined["urgency_rank"] = (
    joined["urgency"].astype(str).str.lower().map(urgency_order)
)
joined["risk_rank"] = joined["risk_band"].map(risk_order)

if joined["urgency_rank"].isna().any() or joined["risk_rank"].isna().any():
    raise ValueError("Unexpected urgency or risk-band value found.")

urgency_queue = (
    joined.sort_values(
        ["urgency_rank", "created_at", "ticket_id"]
    ).head(25).copy()
)

# 7. Build risk-aware queue
risk_queue = (
    joined.sort_values(
        ["urgency_rank", "risk_rank", "created_at", "ticket_id"]
    ).head(25).copy()
)

urgency_queue.to_csv(OUT / "urgency_only_queue.csv", index=False)

# 8. Save required priority queue with exact columns
priority_columns = [
    "ticket_id", "subscriber_id", "urgency",
    "issue_type", "risk_band", "churn_probability"
]
risk_queue[priority_columns].to_csv(
    OUT / "priority_queue.csv", index=False
)

# 9. Calculate distinct-subscriber churn rates
base_churn_rate = float(subscribers["churned"].mean())

def queue_churn_rate(queue):
    distinct = queue.drop_duplicates("subscriber_id")
    return len(distinct), float(distinct["churned"].mean())

urgency_count, urgency_rate = queue_churn_rate(urgency_queue)
risk_count, risk_rate = queue_churn_rate(risk_queue)

evaluation = {
    "base_churn_rate": base_churn_rate,
    "urgency_only_distinct_subscribers": urgency_count,
    "urgency_only_churn_rate": urgency_rate,
    "risk_aware_distinct_subscribers": risk_count,
    "risk_aware_churn_rate": risk_rate,
    "risk_aware_lift": risk_rate / base_churn_rate,
    "urgency_only_low_band_tickets": int(
        urgency_queue["risk_band"].eq("Low").sum()
    )
}

with open(OUT / "queue_evaluation.json", "w") as f:
    json.dump(evaluation, f, indent=4)

print("E5 queue script completed.")
print("Accepted extraction rows:", len(accepted))
print("Urgency-only queue rows:", len(urgency_queue))
print("Risk-aware queue rows:", len(risk_queue))
print("\nPriority queue first row:")
print(risk_queue[priority_columns].head(1).to_string(index=False))
print("\nEvaluation:")
print(json.dumps(evaluation, indent=4))
print("\nSaved:")
print(OUT / "priority_queue.csv")
print(OUT / "queue_evaluation.json")
