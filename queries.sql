-- name: q01_filter
SELECT
    subscriber_id,
    name,
    monthly_charges_inr,
    city
FROM subscribers
WHERE city IN ('Delhi', 'Pune')
  AND monthly_charges_inr BETWEEN 600 AND 900
  AND name LIKE 'A%'
ORDER BY monthly_charges_inr DESC, subscriber_id
LIMIT 10 OFFSET 5;


-- name: q02_plan_summary
SELECT
    p.plan_id,
    COUNT(s.subscriber_id) AS subscribers,
    AVG(s.monthly_charges_inr) AS avg_charges_inr,
    100.0 * SUM(s.churned) / COUNT(s.subscriber_id) AS churn_rate_pct
FROM plans p
INNER JOIN subscribers s
    ON p.plan_id = s.plan_id
GROUP BY p.plan_id
ORDER BY p.plan_id;


-- name: q03_plan_leftjoin
SELECT
    p.plan_id,
    p.plan_name,
    COUNT(s.subscriber_id) AS subscribers
FROM plans p
LEFT JOIN subscribers s
    ON p.plan_id = s.plan_id
GROUP BY p.plan_id, p.plan_name
ORDER BY p.plan_id;


-- name: q04_idle_agents
SELECT
    a.agent_id,
    a.agent_name
FROM agents a
LEFT JOIN tickets t
    ON a.agent_id = t.agent_id
WHERE t.agent_id IS NULL
ORDER BY a.agent_id;


-- name: q05_set_operations
WITH
billing AS (
    SELECT DISTINCT subscriber_id
    FROM tickets
    WHERE category = 'billing'
),
router AS (
    SELECT DISTINCT subscriber_id
    FROM tickets
    WHERE category = 'router'
),
all_rows AS (
    SELECT subscriber_id FROM billing
    UNION ALL
    SELECT subscriber_id FROM router
),
union_rows AS (
    SELECT subscriber_id FROM billing
    UNION
    SELECT subscriber_id FROM router
),
intersect_rows AS (
    SELECT subscriber_id FROM billing
    INTERSECT
    SELECT subscriber_id FROM router
),
billing_only AS (
    SELECT subscriber_id FROM billing
    EXCEPT
    SELECT subscriber_id FROM router
)
SELECT
    (SELECT COUNT(*) FROM all_rows) AS n_union_all,
    (SELECT COUNT(*) FROM union_rows) AS n_union,
    (SELECT COUNT(*) FROM intersect_rows) AS n_intersect,
    (SELECT COUNT(*) FROM billing_only) AS n_billing_only;


-- name: q06_slow_billing_subscribers
WITH subscriber_billing AS (
    SELECT
        subscriber_id,
        COUNT(*) AS n_tickets,
        AVG(resolution_hours) AS avg_hours
    FROM tickets
    WHERE category = 'billing'
      AND resolution_hours IS NOT NULL
    GROUP BY subscriber_id
),
overall_average AS (
    SELECT AVG(resolution_hours) AS overall_avg
    FROM tickets
    WHERE category = 'billing'
      AND resolution_hours IS NOT NULL
)
SELECT
    sb.subscriber_id,
    sb.n_tickets,
    sb.avg_hours
FROM subscriber_billing sb
CROSS JOIN overall_average oa
WHERE sb.avg_hours > oa.overall_avg
ORDER BY sb.avg_hours DESC, sb.subscriber_id
LIMIT 5;


-- name: q07_top_per_city
WITH ranked AS (
    SELECT
        city,
        subscriber_id,
        monthly_charges_inr,
        ROW_NUMBER() OVER (
            PARTITION BY city
            ORDER BY monthly_charges_inr DESC, subscriber_id
        ) AS row_num,
        RANK() OVER (
            PARTITION BY city
            ORDER BY monthly_charges_inr DESC
        ) AS rnk,
        DENSE_RANK() OVER (
            PARTITION BY city
            ORDER BY monthly_charges_inr DESC
        ) AS dense_rnk,
        AVG(monthly_charges_inr) OVER (
            PARTITION BY city
        ) AS city_avg_charges_inr
    FROM subscribers
)
SELECT
    city,
    subscriber_id,
    monthly_charges_inr,
    row_num,
    rnk,
    dense_rnk,
    city_avg_charges_inr
FROM ranked
WHERE row_num <= 3
ORDER BY city, row_num;


-- name: q08_usage_trend
WITH monthly AS (
    SELECT
        subscriber_id,
        month,
        data_gb,
        LAG(data_gb) OVER (
            PARTITION BY subscriber_id
            ORDER BY month
        ) AS previous_usage,
        AVG(data_gb) OVER (
            PARTITION BY subscriber_id
            ORDER BY month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS usage_3m_avg_gb
    FROM monthly_usage
)
SELECT
    subscriber_id,
    MAX(CASE WHEN month = '2026-10' THEN data_gb END) AS usage_oct_gb,
    MAX(CASE WHEN month = '2026-09' THEN data_gb END) AS usage_sep_gb,
    ROUND(
        100.0 * (
            MAX(CASE WHEN month = '2026-10' THEN data_gb END) -
            MAX(CASE WHEN month = '2026-09' THEN data_gb END)
        ) / NULLIF(MAX(CASE WHEN month = '2026-09' THEN data_gb END), 0),
        2
    ) AS usage_change_pct,
    ROUND(
        MAX(CASE WHEN month = '2026-10' THEN usage_3m_avg_gb END),
        2
    ) AS usage_3m_avg_gb
FROM monthly
GROUP BY subscriber_id
ORDER BY subscriber_id;

-- name: q09_features
WITH high_priority AS (
    SELECT subscriber_id, COUNT(*) AS high_priority_tickets
    FROM tickets
    WHERE priority = 'High'
    GROUP BY subscriber_id
),
ticket_summary AS (
    SELECT
        subscriber_id,
        COUNT(*) AS tickets_90d,
        ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours
    FROM tickets
    GROUP BY subscriber_id
),
usage_features AS (
    SELECT
        subscriber_id,
        ROUND(
            100.0 * (usage_oct_gb - usage_sep_gb) /
            NULLIF(usage_sep_gb, 0), 2
        ) AS usage_change_pct,
        ROUND(usage_3m_avg_gb, 2) AS usage_3m_avg_gb
    FROM (
        SELECT
            subscriber_id,
            month,
            MAX(CASE WHEN month = '2026-10'
                THEN data_gb END)
                OVER (PARTITION BY subscriber_id) AS usage_oct_gb,
            MAX(CASE WHEN month = '2026-09'
                THEN data_gb END)
                OVER (PARTITION BY subscriber_id) AS usage_sep_gb,
            AVG(data_gb) OVER (
                PARTITION BY subscriber_id
                ORDER BY month
                ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
            ) AS usage_3m_avg_gb
        FROM monthly_usage
    )
    WHERE month = '2026-10'
)
SELECT
    s.subscriber_id,
    p.line,
    s.contract,
    s.tenure_months,
    s.monthly_charges_inr,
    s.support_calls_30d,
    s.autopay,
    ts.tickets_90d,
    ts.avg_resolution_hours,
    hp.high_priority_tickets,
    uf.usage_change_pct,
    uf.usage_3m_avg_gb,
    s.cancellation_reason,
    s.retention_offer_declined,
    s.churned
FROM subscribers s
INNER JOIN plans p
    ON s.plan_id = p.plan_id
LEFT JOIN ticket_summary ts
    ON s.subscriber_id = ts.subscriber_id
LEFT JOIN high_priority hp
    ON s.subscriber_id = hp.subscriber_id
LEFT JOIN usage_features uf
    ON s.subscriber_id = uf.subscriber_id
ORDER BY s.subscriber_id;
