from pathlib import Path
import json
import time
import warnings

import numpy as np
import pandas as pd
import sklearn

from sklearn.base import clone
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    cross_validate,
    cross_val_predict
)
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import (
    roc_auc_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score
)

from imblearn.over_sampling import SMOTE

warnings.filterwarnings("ignore")

# --------------------------------------------------
# 1. PROJECT PATHS AND INPUT
# --------------------------------------------------

PROJECT = Path("/content/Airtel_Capstone")
OUTPUT = PROJECT / "outputs"
OUTPUT.mkdir(exist_ok=True)

df = pd.read_csv(OUTPUT / "subscriber_features.csv")

print("PART D — MODEL DEVELOPMENT")
print("=" * 65)
print("Input rows:", len(df))

# Preserve original subscriber order.
# Fill missing ticket counts before other processing.
df["tickets_90d"] = df["tickets_90d"].fillna(0)
df["high_priority_tickets"] = df["high_priority_tickets"].fillna(0)

numeric_features = [
    "tenure_months",
    "monthly_charges_inr",
    "support_calls_30d",
    "autopay",
    "tickets_90d",
    "avg_resolution_hours",
    "high_priority_tickets",
    "usage_change_pct",
    "usage_3m_avg_gb"
]

categorical_features = ["line", "contract"]

candidates = numeric_features + categorical_features

y = df["churned"].astype(int)

# Encoding happens before the split, as required.
X = pd.get_dummies(
    df[candidates],
    columns=categorical_features,
    drop_first=True
).astype(float)

feature_names = X.columns.tolist()

# Required split.
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

# --------------------------------------------------
# 2. SPLIT AND BASELINE
# --------------------------------------------------

lazy_predictions = np.zeros(len(y_test), dtype=int)

split_results = {
    "train_rows": int(len(X_train)),
    "test_rows": int(len(X_test)),
    "train_churners": int(y_train.sum()),
    "test_churners": int(y_test.sum()),
    "lazy_accuracy": float(
        accuracy_score(y_test, lazy_predictions)
    ),
    "lazy_recall": float(
        recall_score(y_test, lazy_predictions, zero_division=0)
    )
}

# --------------------------------------------------
# 3. LEAKAGE SCAN
# --------------------------------------------------

leakage_features = numeric_features.copy()

leakage_data = df[leakage_features].copy()

# Median-fill the missing resolution feature for the scan.
leakage_data["avg_resolution_hours"] = (
    leakage_data["avg_resolution_hours"].fillna(
        leakage_data["avg_resolution_hours"].median()
    )
)

# Add the two leakage candidates.
leakage_data["retention_offer_declined"] = (
    df["retention_offer_declined"].fillna(0).astype(float)
)

leakage_data["cancellation_reason"] = (
    df["cancellation_reason"].notna().astype(int)
)

leakage_rows = []

for feature in leakage_data.columns:
    values = leakage_data[feature].astype(float)

    auc = roc_auc_score(y, values)
    direction_free_auc = max(auc, 1 - auc)

    leakage_rows.append({
        "feature": feature,
        "single_feature_auc": direction_free_auc,
        "flagged": bool(direction_free_auc >= 0.90)
    })

leakage_scan = pd.DataFrame(leakage_rows)

leakage_scan.to_csv(
    OUTPUT / "leakage_scan.csv",
    index=False
)

# --------------------------------------------------
# 4. CLEAN VS LEAKAGE MODEL COMPARISON
# --------------------------------------------------

leakage_train = X_train.copy()
leakage_test = X_test.copy()

leakage_train["retention_offer_declined"] = (
    df.loc[X_train.index, "retention_offer_declined"].fillna(0).astype(float)
)
leakage_test["retention_offer_declined"] = (
    df.loc[X_test.index, "retention_offer_declined"].fillna(0).astype(float)
)

leakage_train["cancellation_reason"] = (
    df.loc[X_train.index, "cancellation_reason"].notna().astype(float)
)
leakage_test["cancellation_reason"] = (
    df.loc[X_test.index, "cancellation_reason"].notna().astype(float)
)

leakage_comparison_rows = []

for variant, train_data, test_data in [
    ("clean", X_train, X_test),
    ("with_leaks", leakage_train, leakage_test)
]:
    model = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(max_iter=1000, random_state=42)
    )

    model.fit(train_data, y_train)

    probabilities = model.predict_proba(test_data)[:, 1]
    auc = roc_auc_score(y_test, probabilities)

    coefficients = model.named_steps["logisticregression"].coef_[0]
    absolute_coefficients = np.abs(coefficients)

    largest_index = int(np.argmax(absolute_coefficients))
    largest = float(absolute_coefficients[largest_index])

    other_coefficients = np.delete(
        absolute_coefficients,
        largest_index
    )

    median_other = float(np.median(other_coefficients))

    leakage_comparison_rows.append({
        "variant": variant,
        "test_auc": float(auc),
        "largest_abs_coefficient": largest,
        "median_abs_other_coefficients": median_other
    })

leakage_comparison = pd.DataFrame(leakage_comparison_rows)

leakage_comparison.to_csv(
    OUTPUT / "leakage_model_comparison.csv",
    index=False
)

# --------------------------------------------------
# 5. SIXTEEN MODEL COMPARISON
# --------------------------------------------------

models = {
    "lr": LogisticRegression(max_iter=1000, random_state=42),

    "knn_k3": KNeighborsClassifier(n_neighbors=3),
    "knn_k5": KNeighborsClassifier(n_neighbors=5),
    "knn_k7": KNeighborsClassifier(n_neighbors=7),
    "knn_k9": KNeighborsClassifier(n_neighbors=9),
    "knn_k11": KNeighborsClassifier(n_neighbors=11),
    "knn_k7_manhattan": KNeighborsClassifier(n_neighbors=7, p=1),

    "dt_entropy": DecisionTreeClassifier(
        criterion="entropy", random_state=42
    ),
    "dt_gini": DecisionTreeClassifier(
        criterion="gini", random_state=42
    ),
    "dt_entropy_d4": DecisionTreeClassifier(
        criterion="entropy", max_depth=4, random_state=42
    ),

    "rf_10": RandomForestClassifier(
        n_estimators=10, random_state=42
    ),
    "rf_20": RandomForestClassifier(
        n_estimators=20, random_state=42
    ),
    "rf_50": RandomForestClassifier(
        n_estimators=50, random_state=42
    ),
    "rf_100": RandomForestClassifier(
        n_estimators=100, random_state=42
    ),

    "gb_lr0.1": GradientBoostingClassifier(
        learning_rate=0.1,
        max_depth=3,
        n_estimators=100,
        random_state=42
    ),
    "gb_lr0.5": GradientBoostingClassifier(
        learning_rate=0.5,
        max_depth=3,
        n_estimators=100,
        random_state=42
    )
}

scoring = {
    "f1": "f1",
    "roc_auc": "roc_auc",
    "accuracy": "accuracy"
}

model_rows = []

print("\nRunning 16 model comparisons. This may take a few minutes.")

for name, estimator in models.items():
    pipeline = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        clone(estimator)
    )

    start = time.time()

    scores = cross_validate(
        pipeline,
        X_train,
        y_train,
        cv=cv,
        scoring=scoring,
        return_train_score=True,
        n_jobs=-1
    )

    elapsed = time.time() - start

    auc_mean = float(np.mean(scores["test_roc_auc"]))
    auc_std = float(np.std(scores["test_roc_auc"], ddof=1))

    model_rows.append({
        "model": name,
        "cv_f1_mean": float(np.mean(scores["test_f1"])),
        "cv_f1_std": float(np.std(scores["test_f1"], ddof=1)),
        "cv_auc_mean": auc_mean,
        "cv_auc_std": auc_std,
        "cv_auc_low": auc_mean - 2 * auc_std,
        "cv_auc_high": auc_mean + 2 * auc_std,
        "cv_accuracy_mean": float(np.mean(scores["test_accuracy"])),
        "train_accuracy_mean": float(np.mean(scores["train_accuracy"])),
        "fit_seconds_mean": float(np.mean(scores["fit_time"]))
    })

    print("Completed:", name)

model_comparison = pd.DataFrame(model_rows)

model_comparison.to_csv(
    OUTPUT / "model_comparison.csv",
    index=False
)

# --------------------------------------------------
# 6. IMBALANCE COMPARISON
# --------------------------------------------------

# Fit imputer and scaler on training rows only.
imputer = SimpleImputer(strategy="median")
scaler = StandardScaler()

X_train_imputed = imputer.fit_transform(X_train)
X_test_imputed = imputer.transform(X_test)

X_train_scaled = scaler.fit_transform(X_train_imputed)
X_test_scaled = scaler.transform(X_test_imputed)

imbalance_rows = []

# Strategy A: No correction.
lr_none = LogisticRegression(max_iter=1000, random_state=42)
lr_none.fit(X_train_scaled, y_train)

# Strategy B: Class-weighted.
lr_balanced = LogisticRegression(
    max_iter=1000,
    random_state=42,
    class_weight="balanced"
)
lr_balanced.fit(X_train_scaled, y_train)

# Strategy C: SMOTE on training data only.
smote = SMOTE(random_state=42)

X_smote, y_smote = smote.fit_resample(
    X_train_scaled,
    y_train
)

split_results["smote_train_rows"] = int(len(y_smote))
split_results["smote_train_churners"] = int(y_smote.sum())

lr_smote = LogisticRegression(max_iter=1000, random_state=42)
lr_smote.fit(X_smote, y_smote)

for strategy, model in [
    ("none", lr_none),
    ("class_weight_balanced", lr_balanced),
    ("smote", lr_smote)
]:
    predictions = model.predict(X_test_scaled)
    probabilities = model.predict_proba(X_test_scaled)[:, 1]

    imbalance_rows.append({
        "strategy": strategy,
        "accuracy": accuracy_score(y_test, predictions),
        "precision": precision_score(
            y_test, predictions, zero_division=0
        ),
        "recall": recall_score(
            y_test, predictions, zero_division=0
        ),
        "f1": f1_score(
            y_test, predictions, zero_division=0
        ),
        "roc_auc": roc_auc_score(y_test, probabilities)
    })

imbalance_comparison = pd.DataFrame(imbalance_rows)

imbalance_comparison.to_csv(
    OUTPUT / "imbalance_comparison.csv",
    index=False
)

# --------------------------------------------------
# 7. THRESHOLD ECONOMICS
# --------------------------------------------------

# Use plain logistic regression from the original training split.
plain_lr = LogisticRegression(max_iter=1000, random_state=42)

plain_pipeline = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    plain_lr
)

plain_pipeline.fit(X_train, y_train)

test_probabilities = plain_pipeline.predict_proba(X_test)[:, 1]

threshold_rows = []

for threshold in np.round(np.arange(0.10, 0.701, 0.05), 2):
    predictions = (test_probabilities >= threshold).astype(int)

    tp = int(((predictions == 1) & (y_test.to_numpy() == 1)).sum())
    fp = int(((predictions == 1) & (y_test.to_numpy() == 0)).sum())
    fn = int(((predictions == 0) & (y_test.to_numpy() == 1)).sum())

    precision = precision_score(
        y_test, predictions, zero_division=0
    )
    recall = recall_score(
        y_test, predictions, zero_division=0
    )
    f1 = f1_score(
        y_test, predictions, zero_division=0
    )

    net_value = tp * 0.35 * 4800 - (tp + fp) * 500

    threshold_rows.append({
        "threshold": float(threshold),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "net_value_inr": float(net_value)
    })

threshold_table = pd.DataFrame(threshold_rows)

threshold_table.to_csv(
    OUTPUT / "threshold_table.csv",
    index=False
)

# Select net-value maximum.
# In case of a tie, choose the lower threshold.
net_best = threshold_table.sort_values(
    ["net_value_inr", "threshold"],
    ascending=[False, True]
).iloc[0]

# Select F1 maximum, with lower threshold as tie-breaker.
f1_best = threshold_table.sort_values(
    ["f1", "threshold"],
    ascending=[False, True]
).iloc[0]

chosen_threshold = {
    "threshold": float(net_best["threshold"]),
    "net_value_inr": float(net_best["net_value_inr"]),
    "f1_optimal_threshold": float(f1_best["threshold"]),
    "net_value_at_f1_optimal_inr": float(
        f1_best["net_value_inr"]
    )
}

# --------------------------------------------------
# 8. LOGISTIC REGRESSION COEFFICIENTS
# --------------------------------------------------

fitted_lr = plain_pipeline.named_steps["logisticregression"]

coefficients = pd.DataFrame({
    "feature": feature_names,
    "coefficient": fitted_lr.coef_[0]
})

coefficients.to_csv(
    OUTPUT / "lr_coefficients.csv",
    index=False
)

# --------------------------------------------------
# 9. OUT-OF-FOLD CHURN SCORES FOR ALL SUBSCRIBERS
# --------------------------------------------------

oof_pipeline = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(max_iter=1000, random_state=42)
)

oof_probabilities = cross_val_predict(
    oof_pipeline,
    X,
    y,
    cv=cv,
    method="predict_proba",
    n_jobs=-1
)[:, 1]

threshold = chosen_threshold["threshold"]

risk_bands = np.where(
    oof_probabilities >= threshold,
    "High",
    np.where(oof_probabilities >= threshold / 2, "Medium", "Low")
)

churn_scores = pd.DataFrame({
    "subscriber_id": df["subscriber_id"],
    "churn_probability": np.round(oof_probabilities, 4),
    "risk_band": risk_bands
})

churn_scores.to_csv(
    OUTPUT / "churn_scores.csv",
    index=False
)

oof_auc = roc_auc_score(y, oof_probabilities)

rows_per_band = {}
churn_rate_per_band = {}

for band in ["High", "Medium", "Low"]:
    mask = risk_bands == band

    rows_per_band[band] = int(mask.sum())
    churn_rate_per_band[band] = (
        float(y.to_numpy()[mask].mean()) if mask.sum() else 0.0
    )

churn_summary = {
    "oof_roc_auc": float(oof_auc),
    "threshold": float(threshold),
    "rows_per_band": rows_per_band,
    "churn_rate_per_band": churn_rate_per_band
}

# --------------------------------------------------
# 10. SAVE JSON OUTPUTS
# --------------------------------------------------

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)

save_json(
    OUTPUT / "split_and_baseline.json",
    split_results
)

save_json(
    OUTPUT / "chosen_threshold.json",
    chosen_threshold
)

save_json(
    OUTPUT / "churn_scores_summary.json",
    churn_summary
)

# --------------------------------------------------
# 11. FINAL SUMMARY
# --------------------------------------------------

print("\n" + "=" * 65)
print("PART D SCRIPT COMPLETED")
print("=" * 65)

print("\nSplit and baseline:")
print(json.dumps(split_results, indent=2))

print("\nLeakage scan:")
display(leakage_scan)

print("\nLeakage model comparison:")
display(leakage_comparison)

print("\nModel comparison:")
display(model_comparison)

print("\nImbalance comparison:")
display(imbalance_comparison)

print("\nChosen threshold:")
print(json.dumps(chosen_threshold, indent=2))

print("\nChurn score summary:")
print(json.dumps(churn_summary, indent=2))

print("\nAll Part D output files saved in:")
print(OUTPUT)