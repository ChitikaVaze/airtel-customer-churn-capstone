# Airtel Customer Churn Capstone

## Part B – SQL, Pandas and DuckDB

### B-1. Engine comparison

The execution times measured in this project are:

| engine   | query   |    seconds |
|:---------|:--------|-----------:|
| SQLite   | q07     | 0.00502465 |
| SQLite   | q08     | 0.0145292  |
| pandas   | q07     | 0.00566112 |
| pandas   | q08     | 0.0103776  |
| DuckDB   | q07     | 0.0107799  |
| DuckDB   | q08     | 0.00955101 |

SQLite was fastest for Q07, while Pandas was fastest for Q08 on this dataset.
DuckDB was slower in these particular measurements.

The dataset contains 2,388 subscribers and 14,328 monthly usage records.
These small-dataset timings cannot reliably predict performance on 100 million
rows. DuckDB is a reasonable candidate for a large analytical workload because
it is designed for analytical queries, but a production-scale benchmark is
required before selecting an engine.

#### UNION ALL versus UNION

Q05 results:

- UNION ALL: 1,501
- UNION: 1,261
- INTERSECT: 240
- Billing only: 642

UNION ALL preserves duplicate rows, while UNION removes duplicates.
Use UNION ALL when every occurrence matters and UNION when a unique combined
set is required. The difference of 240 rows reflects overlapping subscribers
in the two groups.

### B-2. Constraint tests

Five invalid inserts were tested:

| Test | Constraint | What it prevents |
|---|---|---|
| fk_unknown_plan | Foreign Key | A subscriber referencing a plan that does not exist. |
| fk_unknown_subscriber | Foreign Key | A ticket referencing a subscriber that does not exist. |
| duplicate_subscriber_id | Primary Key | Duplicate subscriber identifiers. |
| duplicate_phone | UNIQUE | Duplicate phone numbers. |
| null_subscriber_name | NOT NULL | Subscriber records without a name. |

All five invalid inserts were rejected as expected.

The default-value test also passed:
- country = India
- support_calls_30d = 0

These constraints protect data integrity and prevent invalid records from
affecting reporting and churn analysis.

## Part B output files

The outputs folder contains the SQL query results, database counts,
constraint reports, subscriber features, SQL/Pandas reconciliation,
engine comparison, and Q01 unpaged row count.

# Part C — Statistical Evidence

## C-1. Hypothesis testing

The tests use a 5% significance level. The null hypothesis (H0) is the default
assumption tested against an alternative hypothesis (H1).

- **T1 — One-sample t-test:** H0: mean resolution time is 24 hours.
  H1: mean resolution time is different from 24 hours. A one-sample test is
  appropriate because one group is compared with a fixed benchmark.
- **T2 — Independent two-sample t-test:** H0: weekday and weekend mean
  resolution times are equal. H1: they differ. The groups contain independent
  weekday and weekend tickets.
- **T3 — Paired t-test:** H0: mean agent hours-before minus hours-after is zero.
  H1: the mean difference is not zero. A paired test is appropriate because
  before and after measurements belong to the same agents.
- **T4 — One-way ANOVA:** H0: all four metro-city mean resolution times are
  equal. H1: at least one city mean differs. ANOVA compares means across
  more than two groups.
- **T5 — Chi-square test of independence:** H0: city and support channel are
  independent. H1: they are associated. A chi-square test is appropriate
  because both variables are categorical and are summarized in a count table.

### Results

- **T1** — Average resolution time is significantly different from the 24-hour benchmark and is approximately 26.07 hours. (statistic = 7.30, p-value = 3.43919e-13; Reject H0).
- **T2** — There is insufficient evidence of a weekday versus weekend difference in average resolution time. (statistic = -1.34, p-value = 0.179904; Fail to reject H0).
- **T3** — Agent hours after the change are significantly lower on average than before the change. (statistic = 4.82, p-value = 4.19497e-05; Reject H0).
- **T4** — Average resolution time differs significantly among the four metro cities. (statistic = 12.38, p-value = 4.96393e-08; Reject H0).
- **T5** — Support-channel mix is significantly associated with city. (statistic = 42.39, p-value = 1.5393e-07; Reject H0).

## C-2. Type I error and statistical power

The simulation uses 2,000 repeated samples per scenario.

| True mean | Sample size | Rejection rate |
|---:|---:|---:|
| 24 hours | 40 | 0.0685 |
| 28 hours | 40 | 0.2600 |
| 24 hours | 160 | 0.0555 |
| 28 hours | 160 | 0.8915 |

When the true mean is 24 hours, the rejection rate estimates Type I error.
When the true mean is 28 hours, the rejection rate estimates statistical
power (1 minus Type II error).

Increasing the sample size from 40 to 160 requires reviewing 120 additional
tickets per study. The simulation shows how this improves the ability to
detect a four-hour increase in mean resolution time.

## C-3. Chart explanations

- **City-wise resolution bar chart:** Intended for care managers comparing
  average resolution time across four metro cities. A bar chart makes
  differences between city averages easy to compare.
- **Resolution-time histogram:** Intended for operations teams reviewing
  the distribution of ticket-resolution times. A histogram shows the
  concentration and spread of resolution hours.
- **Feature correlation heatmap:** Intended for analysts exploring
  relationships among numeric subscriber features. A heatmap makes
  stronger and weaker correlations easier to identify.

## C-4. Outlier review recommendation

The IQR 1.5 rule identifies 160 unusually slow tickets above the upper
fence. This is a balanced starting point for manual review because it flags
substantially slow tickets without using the stricter 3.0 IQR threshold.

A stricter threshold reduces review workload but may miss moderately slow
tickets. A looser threshold captures more tickets but increases the manual
review effort. Outliers should be reviewed as possible operational cases,
not automatically treated as errors.

## Part C conclusion

The analysis identifies a resolution-time benchmark issue, differences
between metro cities, and a relationship between city and support channel.
Weekday and weekend average resolution times do not show a statistically
significant difference. Sampling, confidence intervals, outlier detection,
and simulation provide additional evidence for operational review.


## Part E — Trade-off Ledger

| ID | alternatives compared | measured numbers and file | choice | what it costs |
|---|---|---|---|---|
| A-2 | Global mean, global median, plan median imputation | MAE: ₹194.38, ₹187.15, and ₹50.25 respectively; `outputs/imputation_experiment.csv` | Plan-median imputation | Requires enough observations within each plan; sparse groups may need a fallback. |
| B-1 | SQLite, pandas, DuckDB | Q07: SQLite 0.005025s, pandas 0.005661s, DuckDB 0.010780s. Q08: pandas 0.010378s, DuckDB 0.009551s, SQLite 0.014529s; `outputs/engine_comparison.csv` | Use the engine that best fits each query; SQLite for Q07 and pandas for Q08 | No single engine was fastest for both measured queries. |
| C-2 | Sample sizes 40 and 160 under the two tested means | At mean 28, rejection rate rose from 0.2600 to 0.8915; at mean 24 it was 0.0685 and 0.0555; `outputs/clt.json` and `outputs/sampling.csv` | Prefer the larger sample for stronger detection in the tested scenario | Larger samples require more observations and review effort. |
| C-4 | IQR outlier rule with different practical strictness | The 1.5×IQR rule identified 160 unusually slow tickets; `outputs/outliers.csv` | Use the 1.5×IQR rule as the review flag | Some moderate outliers may be missed, while looser rules increase manual review. |
| D-2 | Logistic regression, KNN, decision trees, random forest, gradient boosting | Logistic regression had the highest mean CV AUC, 0.878259, and mean CV F1, 0.544661; `outputs/model_comparison.csv` | Logistic regression | It is not guaranteed to capture every nonlinear relationship in the data. |
| D-3 | No balancing, class weighting, SMOTE | Recall/F1: none 0.3485/0.4554; class weight 0.7576/0.5000; SMOTE 0.7424/0.4975; `outputs/imbalance_comparison.csv` | Class weighting | Accuracy decreased from 0.8849 to 0.7908, and precision decreased from 0.6571 to 0.3731. |
| D-4 | Classification thresholds from 0.10 to 0.70 | Threshold 0.30 achieved the highest measured net value, ₹27,160; threshold 0.25 achieved ₹26,700; `outputs/threshold_table.csv` and `outputs/chosen_threshold.json` | Threshold 0.30 | Recall at 0.30 was 0.5606, so some churners remain undetected. |
| E-1 | Extraction with 1, 2, or 3 maximum attempts | Accepted: 230/300, 293/300, and 293/300; mean attempts at 2 and 3 were 1.2333 and 1.2567; `outputs/extraction_tradeoff.csv` | Maximum 2 attempts | Seven records remain rejected; a third attempt added no accepted records in this experiment. |
| E-2 | Retrieval configurations across chunk types, top-k and thresholds | Chosen article retrieval: k=3, threshold=0.30; hit@1 article 0.70; `outputs/rag_choice.json` and `outputs/retrieval_eval.csv` | Article chunks, k=3, threshold 0.30 | The selected evaluation still had 11 over-refusals; retrieval quality is not perfect. |
| E-4 | Urgency-only versus risk-aware ticket prioritisation | Churn rate: 0.12 versus 0.6087; risk-aware lift 4.39×; urgency-only included 17 Low-band tickets; `outputs/queue_evaluation.json` | Risk-aware queue | It contains 23 distinct subscribers across 25 tickets, so some subscribers have multiple tickets. |



## Part E — Decision Memo

### Recommendation to the Care Team

Prioritise tickets using the risk-aware queue, while retaining urgency as the first sorting rule. The queue ranks urgent tickets first, then High, Medium and Low churn-risk bands, followed by creation time and ticket ID. This keeps operational urgency visible while directing attention towards subscribers with higher predicted churn risk.

The measured base churn rate was 13.86%. The urgency-only queue had a 12.00% churn rate among 25 distinct subscribers. The risk-aware queue reached 60.87% among 23 distinct subscribers, a 4.39× lift. Its first ticket was T0003, with a High risk band and churn probability of 0.7427.

The selected churn model was logistic regression, with mean cross-validation AUC of 0.8783. The chosen classification threshold is 0.30, which produced the highest measured net value of ₹27,160. Extraction uses a maximum of 2 attempts, accepting 293 of 300 records. The retrieval configuration uses article chunks, k=3 and threshold=0.30.

### Three Biggest Risks

1. **Synthetic data and limited generalisation:** Results may not represent real customer behaviour or operational performance. Validate on real, representative data before deployment.
2. **Model and language-system stand-ins:** The language model and hash-based embeddings are stand-ins; production extraction and retrieval may behave differently.
3. **Prediction and prioritisation errors:** A 0.30 threshold still misses some churners, and risk scores can drift. Monitor performance, review queue outcomes and retain human oversight.

Use this queue as a decision-support tool, not an automatic substitute for care-team judgement.
# Missing README Answers

### A-1. Data quality findings
The audit found 30 exact duplicate rows and 20 remaining duplicate subscriber keys. It also identified 90 missing tenure values, 90 billing-total mismatches, and 12 invalid plan references (5 missing and 7 unknown). These issues can distort customer counts, customer-value calculations and plan-level churn analysis. The cleaning and validation process ensures the cleaned dataset has zero rows with violations. See `outputs/audit_report.csv` and `outputs/validation_report.csv`.

### D-1. Leakage detection
The leakage scan identified `retention_offer_declined` and `cancellation_reason` as leakage candidates. Their single-feature AUCs were approximately 0.923 and 1.000. The clean logistic-regression model achieved test AUC 0.860, while the model with leakage features achieved 1.000. These fields may only become available after a retention interaction or cancellation decision, so they must not be used for an earlier churn prediction. See `outputs/leakage_scan.csv` and `outputs/leakage_model_comparison.csv`.

### D-5. Logistic-regression coefficients
The logistic-regression coefficients describe associations between model features and predicted churn. The tenure coefficient is approximately -0.43, while the monthly-charge coefficient is approximately +0.90. This suggests longer-tenure subscribers have lower predicted churn odds and higher-charge subscribers have higher predicted churn odds in this model. These associations do not prove causation. See `outputs/lr_coefficients.csv`.

# How to run

Run these commands from the repository root in the listed order:

```bash
python -m pip install -r requirements.txt
python generate_data.py
python part_a_ingest.py
python part_a_clean.py
python build_db.py
python run_queries.py
python part_b_reconcile.py
python part_c_stats.py
python part_d_model.py
python part_e_extract.py
python part_e_queue.py
pytest -q tests/test_charts.py
pytest -q tests/test_app.py
```


### A-2. Imputation experiment
Plan-median imputation achieved the lowest measured MAE of ₹50.25, compared with global median MAE ₹187.15 and global mean MAE ₹194.38. Plan-level medians better reflect differences between subscription plans. Sparse plan groups still require a fallback. See `outputs/imputation_experiment.csv`.

### D-2. Model family comparison
Logistic regression achieved the highest mean cross-validation AUC of 0.878259 and mean F1 of 0.544661 among the tested models. It was selected for its measured performance and interpretability. More complex models did not outperform it on mean CV AUC. See `outputs/model_comparison.csv`.

### D-3. Class-imbalance strategy
Class weighting improved recall from 0.3485 to 0.7576 and F1 from 0.4554 to 0.5000 compared with no balancing. Accuracy decreased from 0.8849 to 0.7908. Class weighting was selected to improve detection of churners while accepting lower precision and accuracy. See `outputs/imbalance_comparison.csv`.

### D-4. Classification threshold
A threshold of 0.30 achieved the highest measured net value of ₹27,160, compared with ₹26,700 at the F1-optimal threshold of 0.25. At 0.30, precision was 0.5286 and recall was 0.5606. This threshold balances the measured business value against missed churners. See `outputs/threshold_table.csv` and `outputs/chosen_threshold.json`.

### E-1. Extraction retries and prompt cleaning
With maximum attempts set to 2, extraction accepted 293 of 300 records and rejected 7. Increasing the maximum to 3 did not increase the accepted count. Prompt cleaning removed 327 exclamation marks and reduced the text from 28,905 to 28,469 characters (1.51%). Two attempts were selected because the third attempt added no accepted records. See `outputs/extraction_tradeoff.csv` and `outputs/prompt_cleaning.json`.

### E-2. Retrieval configuration
The selected retrieval configuration uses article chunks, k=3 and a similarity threshold of 0.30. In the evaluation, it recorded 19 correct answers, zero wrong answers, 11 over-refusals and 10 correct refusals, with zero hallucinations. The configuration favours avoiding unsupported answers, but the over-refusals show that some answerable questions may still be declined. Hash-based embeddings are a stand-in and require production validation. See `outputs/rag_choice.json` and `outputs/retrieval_eval.csv`.

### E-3. Guard rules and prompt-injection defence
The six-rule prompt configuration reduced measured hallucinations from 16 to 0 and injected instructions obeyed from 4 to 0, compared with the bare prompt. Guard rules and prompt instructions provide useful protection, but they cannot guarantee that every malicious or ambiguous input will be handled correctly. Human review and ongoing testing remain necessary. See `outputs/prompt_ablation.csv`.

### E-4. Ticket prioritisation
The risk-aware queue achieved a churn rate of 60.87% among 23 distinct subscribers, compared with 12.00% among 25 distinct subscribers in the urgency-only queue. The measured lift was 4.39 times, while the urgency-only queue included 17 Low-risk-band tickets. The risk-aware queue is preferred for targeted retention, while urgency should remain the first sorting rule for operationally urgent cases. See `outputs/queue_evaluation.json` and `outputs/priority_queue.csv`.
