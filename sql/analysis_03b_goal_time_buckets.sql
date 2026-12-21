WITH classified AS (
    SELECT
        goal_id,
        match_minute,
        is_overtime,
        CASE
            WHEN match_minute BETWEEN 1 AND 15 THEN '01-15'
            WHEN match_minute BETWEEN 16 AND 30 THEN '16-30'
            WHEN match_minute BETWEEN 31 AND 45 THEN '31-45'
            WHEN match_minute BETWEEN 46 AND 60 THEN '46-60'
            WHEN match_minute BETWEEN 61 AND 75 THEN '61-75'
            WHEN match_minute BETWEEN 76 AND 90 THEN '76-90'
            WHEN match_minute BETWEEN 91 AND 120 THEN '91-120'
            WHEN match_minute IS NULL THEN 'MISSING'
            ELSE 'ANOMALY'
        END AS minute_bucket
    FROM bundesliga.fact_goal
)
SELECT
    minute_bucket,
    COUNT(*) AS goal_events,
    COUNT(*) FILTER (
        WHERE is_overtime = TRUE
    ) AS overtime_flagged,
    COUNT(*) FILTER (
        WHERE is_overtime = FALSE
    ) AS not_overtime_flagged,
    ROUND(
        100.0 * COUNT(*) / SUM(COUNT(*)) OVER (),
        2
    ) AS pct_of_all_events
FROM classified
GROUP BY minute_bucket
ORDER BY
    CASE minute_bucket
        WHEN '01-15' THEN 1
        WHEN '16-30' THEN 2
        WHEN '31-45' THEN 3
        WHEN '46-60' THEN 4
        WHEN '61-75' THEN 5
        WHEN '76-90' THEN 6
        WHEN '91-120' THEN 7
        WHEN 'MISSING' THEN 8
        ELSE 9
    END;

SELECT
    match_minute,
    is_overtime,
    COUNT(*) AS events
FROM bundesliga.fact_goal
WHERE match_minute BETWEEN 1 AND 90
GROUP BY match_minute, is_overtime
ORDER BY match_minute, is_overtime;
