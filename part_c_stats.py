
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path(__file__).resolve().parent
OUT = BASE / "outputs"
OUT.mkdir(exist_ok=True)

# --------------------------------------------------
# 1. Load input files and prepare closed tickets
# --------------------------------------------------
tickets = pd.read_csv(BASE / "data/clean/tickets.csv")
agents = pd.read_csv(BASE / "data/agents.csv")
features = pd.read_csv(OUT / "subscriber_features.csv")

closed = tickets[tickets["resolution_hours"].notna()].copy()
closed["resolution_hours"] = pd.to_numeric(
    closed["resolution_hours"], errors="raise"
)
closed = closed.reset_index(drop=True)

values = closed["resolution_hours"]
population_mean = values.mean()

METRO = ["Bengaluru", "Delhi", "Hyderabad", "Mumbai"]

# --------------------------------------------------
# 2. Descriptive statistics
# --------------------------------------------------
descriptive_values = {
    "n": len(values),
    "mean": values.mean(),
    "median": values.median(),
    "std_sample": values.std(ddof=1),
    "std_population": values.std(ddof=0),
    "skew": values.skew(),
    "q1": values.quantile(0.25),
    "q3": values.quantile(0.75)
}

pd.DataFrame(
    list(descriptive_values.items()),
    columns=["metric", "value"]
).to_csv(OUT / "descriptives.csv", index=False)

# --------------------------------------------------
# 3. Outlier detection: upper fence only
# --------------------------------------------------
q1 = values.quantile(0.25)
q3 = values.quantile(0.75)
iqr = q3 - q1
population_std = values.std(ddof=0)

outlier_rows = []

for multiplier in [1.0, 1.5, 3.0]:
    upper_fence = q3 + multiplier * iqr
    count = int((values > upper_fence).sum())

    outlier_rows.append({
        "method": "IQR",
        "parameter": multiplier,
        "count": count
    })

z_scores = (values - population_mean) / population_std

outlier_rows.append({
    "method": "z-score",
    "parameter": 3,
    "count": int((z_scores.abs() > 3).sum())
})

pd.DataFrame(outlier_rows).to_csv(
    OUT / "outliers.csv", index=False
)

# --------------------------------------------------
# 4. Sampling comparison
# --------------------------------------------------
srs = closed.sample(n=400, random_state=7)

stratified = closed.groupby(
    "city", group_keys=False
).sample(frac=400 / len(closed), random_state=7)

convenience = closed.sort_values(
    ["city", "ticket_id"]
).head(400)

population_city_share = closed["city"].value_counts(
    normalize=True
)

sampling_rows = []

for method, sample in [
    ("srs", srs),
    ("stratified", stratified),
    ("convenience", convenience)
]:
    sample_city_share = sample["city"].value_counts(
        normalize=True
    )

    city_tvd = 0.5 * sum(
        abs(
            sample_city_share.get(city, 0)
            - population_city_share.get(city, 0)
        )
        for city in population_city_share.index
    )

    sampling_rows.append({
        "method": method,
        "n": len(sample),
        "mean_error": abs(
            sample["resolution_hours"].mean() - population_mean
        ),
        "city_tvd": city_tvd
    })

pd.DataFrame(sampling_rows).to_csv(
    OUT / "sampling.csv", index=False
)

# --------------------------------------------------
# 5. Central Limit Theorem simulation
# --------------------------------------------------
rng = np.random.default_rng(42)
population_array = values.to_numpy()

sample_means = [
    rng.choice(
        population_array,
        size=50,
        replace=True
    ).mean()
    for _ in range(500)
]

clt = {
    "empirical_sd_of_means": float(np.std(sample_means, ddof=1)),
    "theoretical_se": float(values.std(ddof=0) / np.sqrt(50)),
    "ratio": float(
        np.std(sample_means, ddof=1)
        / (values.std(ddof=0) / np.sqrt(50))
    ),
    "skew_of_means": float(pd.Series(sample_means).skew()),
    "skew_of_population": float(values.skew())
}

with open(OUT / "clt.json", "w") as f:
    json.dump(clt, f, indent=4)

# --------------------------------------------------
# 6. Hypothesis tests T1-T5
# --------------------------------------------------
test_rows = []

def add_test(test_id, description, statistic, df, p_value):
    test_rows.append({
        "test_id": test_id,
        "description": description,
        "statistic": statistic,
        "df": df,
        "p_value": p_value,
        "decision": (
            "Reject H0" if p_value < 0.05
            else "Fail to reject H0"
        )
    })

# T1: One-sample t-test against 24 hours
n = len(values)
t1 = (values.mean() - 24) / (
    values.std(ddof=1) / np.sqrt(n)
)
add_test(
    "T1",
    "One-sample test: mean resolution time versus 24 hours",
    t1,
    n - 1,
    2 * stats.t.sf(abs(t1), n - 1)
)

# T2: Weekday versus weekend
dates = pd.to_datetime(closed["created_at"])
weekday = closed.loc[
    dates.dt.dayofweek < 5, "resolution_hours"
]
weekend = closed.loc[
    dates.dt.dayofweek >= 5, "resolution_hours"
]

n1, n2 = len(weekday), len(weekend)
t2 = (weekday.mean() - weekend.mean()) / np.sqrt(
    weekday.var(ddof=1) / n1
    + weekend.var(ddof=1) / n2
)
df2 = n1 + n2 - 2

add_test(
    "T2",
    "Weekday versus weekend mean resolution time",
    t2,
    df2,
    2 * stats.t.sf(abs(t2), df2)
)

# T3: Paired agent before versus after
differences = agents["hours_before"] - agents["hours_after"]
n3 = len(differences)
t3 = differences.mean() / (
    differences.std(ddof=1) / np.sqrt(n3)
)

add_test(
    "T3",
    "Paired test: agent hours before versus after",
    t3,
    n3 - 1,
    2 * stats.t.sf(abs(t3), n3 - 1)
)

# T4: One-way ANOVA across four metro cities
groups = [
    closed.loc[
        closed["city"] == city, "resolution_hours"
    ].to_numpy()
    for city in METRO
]

f_stat, p4 = stats.f_oneway(*groups)

add_test(
    "T4",
    "ANOVA: mean resolution time across four metro cities",
    f_stat,
    3,
    p4
)

# T5: Chi-square city versus channel
metro_tickets = closed[closed["city"].isin(METRO)]
contingency = pd.crosstab(
    metro_tickets["city"],
    metro_tickets["channel"]
)

chi2, p5, df5, expected = stats.chi2_contingency(
    contingency
)

add_test(
    "T5",
    "Chi-square: city versus support channel independence",
    chi2,
    df5,
    p5
)

pd.DataFrame(test_rows).to_csv(
    OUT / "hypothesis_tests.csv", index=False
)

# --------------------------------------------------
# 7. Confidence intervals for four metro cities
# --------------------------------------------------
ci_rows = []

for city in METRO:
    city_values = closed.loc[
        closed["city"] == city, "resolution_hours"
    ]

    n_city = len(city_values)
    mean_city = city_values.mean()
    se = city_values.std(ddof=1) / np.sqrt(n_city)
    critical = stats.t.ppf(0.975, n_city - 1)

    ci_rows.append({
        "city": city,
        "n": n_city,
        "mean": mean_city,
        "ci_low": mean_city - critical * se,
        "ci_high": mean_city + critical * se
    })

pd.DataFrame(ci_rows).to_csv(
    OUT / "confidence_intervals.csv", index=False
)

# --------------------------------------------------
# 8. Type I error and power simulation
# --------------------------------------------------
error_rows = []

for true_mean, sample_size in [
    (24, 40),
    (28, 40),
    (24, 160),
    (28, 160)
]:
    shifted = (
        population_array - population_mean + true_mean
    )

    rng = np.random.default_rng(11)
    critical = stats.t.ppf(0.975, sample_size - 1)
    rejections = 0
    simulations = 2000

    for _ in range(simulations):
        sample = rng.choice(
            shifted,
            size=sample_size,
            replace=True
        )

        statistic = (
            sample.mean() - 24
        ) / (
            sample.std(ddof=1) / np.sqrt(sample_size)
        )

        if abs(statistic) > critical:
            rejections += 1

    error_rows.append({
        "true_mean": true_mean,
        "sample_size": sample_size,
        "rejection_rate": rejections / simulations
    })

pd.DataFrame(error_rows).to_csv(
    OUT / "error_rates.csv", index=False
)

print("Part C statistical analysis completed.")
print("Closed tickets:", len(closed))
print("All seven statistical output files regenerated.")
