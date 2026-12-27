
import os
import re
import json
import hashlib
import random
import pandas as pd
import numpy as np
from collections import Counter

PROJECT = "/content/Airtel_Capstone"
DATA = os.path.join(PROJECT, "data")
CLEAN = os.path.join(DATA, "clean")
OUTPUT = os.path.join(PROJECT, "outputs")

os.makedirs(CLEAN, exist_ok=True)
os.makedirs(OUTPUT, exist_ok=True)

# --------------------------------------------------
# 1. READ RAW DATA
# --------------------------------------------------

def read_raw():
    df = pd.read_csv(
        os.path.join(DATA, "raw_subscribers.csv"),
        dtype=str,
        keep_default_na=False
    )

    for col in df.columns:
        df[col] = (
            df[col].astype(str)
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )

    return df


def missing_mask(series):
    return series.astype(str).str.strip().str.lower().isin(
        ["", "na", "null", "none"]
    )


# --------------------------------------------------
# 2. CLEAN SUBSCRIBERS
# --------------------------------------------------

def clean_subscribers():

    df = read_raw()

    # Preserve file order for duplicate resolution
    df["_file_order"] = range(len(df))

    # Convert placeholders to missing
    for col in df.columns:
        if col not in ["cancellation_reason", "_file_order"]:
            df.loc[missing_mask(df[col]), col] = np.nan

    # Standardisation
    df["name"] = df["name"].apply(
        lambda x: x.title() if pd.notna(x) else x
    )

    df["city"] = df["city"].apply(
        lambda x: x.title() if pd.notna(x) else x
    )

    df["phone"] = df["phone"].apply(
        lambda x: re.sub(r"\D", "", str(x))[-10:]
        if pd.notna(x) else x
    )

    df["contract"] = (
        df["contract"].astype("string")
        .str.lower()
        .str.replace(" ", "-", regex=False)
        .replace({"mnth-to-month": "month-to-month"})
    )

    # Exact duplicates
    before = len(df)
    df = df.drop_duplicates(keep="first").copy()
    exact_dropped = before - len(df)

    # Stale subscriber duplicates
    df["_last_updated_sort"] = pd.to_datetime(
        df["last_updated"], errors="coerce"
    )

    df = df.sort_values(
        ["_last_updated_sort", "_file_order"],
        kind="mergesort",
        na_position="first"
    )

    before = len(df)
    df = df.drop_duplicates(
        subset=["subscriber_id"], keep="last"
    ).copy()

    stale_dropped = before - len(df)

    # Reject missing or unknown plans
    plans = pd.read_csv(
        os.path.join(DATA, "plans.csv"),
        dtype=str,
        keep_default_na=False
    )

    known_plans = set(plans["plan_id"].str.strip())

    missing_plan = missing_mask(df["plan_id"])
    unknown_plan = (
        ~missing_plan
        & ~df["plan_id"].astype(str).str.strip().isin(known_plans)
    )

    rejected = []

    for _, row in df[missing_plan].iterrows():
        rejected.append({
            "entity": "subscriber",
            "record_id": row["subscriber_id"],
            "reason": "missing_plan_id"
        })

    for _, row in df[unknown_plan].iterrows():
        rejected.append({
            "entity": "subscriber",
            "record_id": row["subscriber_id"],
            "reason": "unknown_plan_id"
        })

    df = df[~(missing_plan | unknown_plan)].copy()

    # Save original values for imputation experiment
    experiment_source = df[
        ["subscriber_id", "plan_id", "monthly_charges_inr"]
    ].copy()

    # Numeric conversions
    numeric_cols = [
        "tenure_months",
        "monthly_charges_inr",
        "support_calls_30d",
        "total_billed_inr",
        "retention_offer_declined",
        "churned"
    ]

    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Invalid tenure and charges become missing
    df.loc[
        ~df["tenure_months"].between(1, 72),
        "tenure_months"
    ] = np.nan

    df.loc[
        df["monthly_charges_inr"] <= 0,
        "monthly_charges_inr"
    ] = np.nan

    # Imputation flags
    df["tenure_months_imputed"] = (
        df["tenure_months"].isna()
    )

    df["monthly_charges_inr_imputed"] = (
        df["monthly_charges_inr"].isna()
    )

    df["support_calls_30d_imputed"] = (
        df["support_calls_30d"].isna()
    )

    tenure_imputed = int(df["tenure_months_imputed"].sum())
    charges_imputed = int(
        df["monthly_charges_inr_imputed"].sum()
    )
    calls_imputed = int(
        df["support_calls_30d_imputed"].sum()
    )

    # Median imputation
    tenure_median = df["tenure_months"].median()
    calls_median = df["support_calls_30d"].median()
    global_charge_median = df["monthly_charges_inr"].median()

    df["tenure_months"] = df["tenure_months"].fillna(
        tenure_median
    )

    df["support_calls_30d"] = df[
        "support_calls_30d"
    ].fillna(calls_median)

    plan_medians = df.groupby(
        "plan_id"
    )["monthly_charges_inr"].transform("median")

    df["monthly_charges_inr"] = (
        df["monthly_charges_inr"]
        .fillna(plan_medians)
        .fillna(global_charge_median)
    )

    # Signup date
    parsed_dates = pd.to_datetime(
        df["signup_date"], errors="coerce"
    )

    df["signup_date_invalid"] = parsed_dates.isna()

    df["signup_date"] = (
        parsed_dates.dt.strftime("%Y-%m-%d")
        .fillna("")
    )

    # Billing mismatch: only records without imputed inputs
    total = df["total_billed_inr"]

    eligible = (
        ~df["tenure_months_imputed"]
        & ~df["monthly_charges_inr_imputed"]
        & total.notna()
    )

    mismatch = (
        total - (
            df["tenure_months"] *
            df["monthly_charges_inr"]
        )
    ).abs() > 0.01

    df["billing_mismatch"] = eligible & mismatch

    billing_flagged = int(df["billing_mismatch"].sum())
    signup_invalid = int(df["signup_date_invalid"].sum())

    # Exact output columns
    final_columns = [
        "subscriber_id",
        "name",
        "phone",
        "city",
        "plan_id",
        "contract",
        "tenure_months",
        "monthly_charges_inr",
        "support_calls_30d",
        "autopay",
        "signup_date",
        "cancellation_reason",
        "retention_offer_declined",
        "churned",
        "tenure_months_imputed",
        "monthly_charges_inr_imputed",
        "support_calls_30d_imputed",
        "billing_mismatch",
        "signup_date_invalid"
    ]

    df = df.sort_values(
        "subscriber_id", kind="mergesort"
    ).reset_index(drop=True)

    # Required integer columns
    for col in [
        "tenure_months",
        "support_calls_30d",
        "retention_offer_declined",
        "churned"
    ]:
        df[col] = df[col].round().astype(int)

    df = df[final_columns]

    return (
        df,
        rejected,
        experiment_source,
        {
            "exact_duplicates_dropped": exact_dropped,
            "stale_key_duplicates_dropped": stale_dropped,
            "rejected_subscribers": len(rejected),
            "imputed_tenure_months": tenure_imputed,
            "imputed_monthly_charges_inr": charges_imputed,
            "imputed_support_calls_30d": calls_imputed,
            "billing_mismatch_flagged": billing_flagged,
            "signup_date_invalid_flagged": signup_invalid,
            "subscribers_out": len(df)
        }
    )


# --------------------------------------------------
# 3. CLEAN TICKETS AND MONTHLY USAGE
# --------------------------------------------------

def clean_other_sources(clean_ids):

    rejected = []

    with open(
        os.path.join(OUTPUT, "tickets_fetched.json"),
        "r"
    ) as f:
        tickets = json.load(f)

    ticket_df = pd.DataFrame(tickets)

    orphan_tickets = ~ticket_df[
        "subscriber_id"
    ].isin(clean_ids)

    for _, row in ticket_df[orphan_tickets].iterrows():
        rejected.append({
            "entity": "ticket",
            "record_id": row["ticket_id"],
            "reason": "orphan_subscriber"
        })

    ticket_df = ticket_df[~orphan_tickets].copy()

    ticket_df["created_at"] = pd.to_datetime(
        ticket_df["created_at"],
        errors="coerce"
    ).dt.strftime("%Y-%m-%dT%H:%M:%S")

    ticket_df["created_at"] = ticket_df[
        "created_at"
    ].fillna("")

    ticket_df = ticket_df.sort_values(
        "ticket_id"
    ).reset_index(drop=True)

    ticket_df.to_csv(
        os.path.join(CLEAN, "tickets.csv"),
        index=False
    )

    # Monthly usage
    usage = pd.read_csv(
        os.path.join(DATA, "monthly_usage.csv"),
        dtype=str,
        keep_default_na=False
    )

    orphan_usage = ~usage["subscriber_id"].isin(clean_ids)

    for _, row in usage[orphan_usage].iterrows():
        rejected.append({
            "entity": "monthly_usage",
            "record_id": (
                str(row["subscriber_id"]) + "|" +
                str(row["month"])
            ),
            "reason": "orphan_subscriber"
        })

    usage = usage[~orphan_usage].copy()

    usage["data_gb"] = pd.to_numeric(
        usage["data_gb"], errors="coerce"
    )

    usage = usage.sort_values(
        ["subscriber_id", "month"]
    ).reset_index(drop=True)

    usage.to_csv(
        os.path.join(CLEAN, "monthly_usage.csv"),
        index=False
    )

    return (
        rejected,
        len(ticket_df),
        len(usage)
    )


# --------------------------------------------------
# 4. RUN COMPLETE CLEANING
# --------------------------------------------------

def run_cleaning():

    subscribers, rejected, experiment_source, log = (
        clean_subscribers()
    )

    subscribers.to_csv(
        os.path.join(CLEAN, "subscribers.csv"),
        index=False
    )

    clean_ids = set(subscribers["subscriber_id"])

    other_rejected, tickets_out, usage_out = (
        clean_other_sources(clean_ids)
    )

    rejected.extend(other_rejected)

    log["tickets_out"] = tickets_out
    log["usage_rows_out"] = usage_out
    log["rejected_tickets"] = sum(
        x["entity"] == "ticket" for x in rejected
    )
    log["rejected_usage_rows"] = sum(
        x["entity"] == "monthly_usage"
        for x in rejected
    )

    pd.DataFrame(
        rejected,
        columns=["entity", "record_id", "reason"]
    ).to_csv(
        os.path.join(OUTPUT, "rejected_rows.csv"),
        index=False
    )

    return subscribers, experiment_source, log


# --------------------------------------------------
# 5. REPRODUCIBILITY: TWO COMPLETE RUNS
# --------------------------------------------------

subscribers, experiment_source, log = run_cleaning()

with open(
    os.path.join(CLEAN, "subscribers.csv"), "rb"
) as f:
    log["sha256_run1"] = hashlib.sha256(
        f.read()
    ).hexdigest()

subscribers, experiment_source, log = run_cleaning()

with open(
    os.path.join(CLEAN, "subscribers.csv"), "rb"
) as f:
    log["sha256_run2"] = hashlib.sha256(
        f.read()
    ).hexdigest()

with open(
    os.path.join(OUTPUT, "clean_log.json"),
    "w"
) as f:
    json.dump(log, f, indent=4)


# --------------------------------------------------
# 6. IMPUTATION EXPERIMENT
# --------------------------------------------------

source = experiment_source.copy()

source["monthly_charges_inr"] = pd.to_numeric(
    source["monthly_charges_inr"],
    errors="coerce"
)

source = source[
    source["monthly_charges_inr"].notna()
    & (source["monthly_charges_inr"] > 0)
].sort_values("subscriber_id").reset_index(drop=True)

rng = random.Random(7)

selected = rng.sample(
    range(len(source)), 200
)

test = source.iloc[selected].copy()
train = source.drop(index=selected).copy()

global_mean = train["monthly_charges_inr"].mean()
global_median = train["monthly_charges_inr"].median()

plan_medians = train.groupby(
    "plan_id"
)["monthly_charges_inr"].median()

plan_predictions = test["plan_id"].map(
    plan_medians
).fillna(global_median)

experiment = pd.DataFrame([
    {
        "strategy": "global_mean",
        "mae_inr": (
            test["monthly_charges_inr"] - global_mean
        ).abs().mean()
    },
    {
        "strategy": "global_median",
        "mae_inr": (
            test["monthly_charges_inr"] - global_median
        ).abs().mean()
    },
    {
        "strategy": "plan_median",
        "mae_inr": (
            test["monthly_charges_inr"] - plan_predictions
        ).abs().mean()
    }
])

experiment.to_csv(
    os.path.join(OUTPUT, "imputation_experiment.csv"),
    index=False
)


# --------------------------------------------------
# 7. UPDATE VALIDATION REPORT: RAW AND CLEAN
# --------------------------------------------------

import sys
sys.path.insert(0, PROJECT)

from schema_check import SCHEMA, validate_record


def validation_counts(frame):

    counts = Counter()
    bad_rows = 0

    for record in frame.to_dict("records"):
        errors = validate_record(record, SCHEMA)

        if errors:
            bad_rows += 1

        for field, rule in errors:
            counts[(field, rule)] += 1

    return counts, bad_rows


raw = pd.read_csv(
    os.path.join(DATA, "raw_subscribers.csv"),
    dtype=str,
    keep_default_na=False
)

clean = pd.read_csv(
    os.path.join(CLEAN, "subscribers.csv"),
    dtype=str,
    keep_default_na=False
)

raw_counts, raw_bad = validation_counts(raw)
clean_counts, clean_bad = validation_counts(clean)

validation_rows = []

for (field, rule), count in sorted(raw_counts.items()):
    validation_rows.append({
        "stage": "raw",
        "field": field,
        "rule": rule,
        "violations": count
    })

validation_rows.append({
    "stage": "raw",
    "field": "ALL",
    "rule": "rows_with_any_violation",
    "violations": raw_bad
})

for (field, rule), count in sorted(clean_counts.items()):
    validation_rows.append({
        "stage": "clean",
        "field": field,
        "rule": rule,
        "violations": count
    })

validation_rows.append({
    "stage": "clean",
    "field": "ALL",
    "rule": "rows_with_any_violation",
    "violations": clean_bad
})

pd.DataFrame(
    validation_rows,
    columns=["stage", "field", "rule", "violations"]
).to_csv(
    os.path.join(OUTPUT, "validation_report.csv"),
    index=False
)


# --------------------------------------------------
# 8. FINAL SUMMARY
# --------------------------------------------------

print("\n================================")
print("AIRTEL CAPSTONE PART A CLEANING")
print("================================")

for key, value in log.items():
    print(key, ":", value)

print("\nIMPUTATION EXPERIMENT:")
print(experiment.to_string(index=False))

print("\nVALIDATION:")
print("Raw rows with violations:", raw_bad)
print("Clean rows with violations:", clean_bad)

print("\nCLEANING SCRIPT COMPLETED!")
