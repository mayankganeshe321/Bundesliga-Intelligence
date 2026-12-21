SELECT
    COUNT(*) AS total_goal_events,
    COUNT(*) FILTER (
        WHERE match_minute IS NULL
    ) AS missing_minutes,
    COUNT(*) FILTER (
        WHERE match_minute = 0
    ) AS zero_minutes,
    COUNT(*) FILTER (
        WHERE match_minute < 0
    ) AS negative_minutes,
    COUNT(*) FILTER (
        WHERE match_minute BETWEEN 1 AND 90
    ) AS regular_time_minutes,
    COUNT(*) FILTER (
        WHERE match_minute > 90 AND match_minute <= 120
    ) AS extra_time_minutes,
    COUNT(*) FILTER (
        WHERE match_minute > 120
    ) AS above_120_minutes,
    MIN(match_minute) AS minimum_minute,
    MAX(match_minute) AS maximum_minute,
    COUNT(*) FILTER (
        WHERE is_overtime = TRUE
    ) AS overtime_flagged_events
FROM bundesliga.fact_goal;

SELECT
    match_minute,
    COUNT(*) AS goal_events
FROM bundesliga.fact_goal
WHERE match_minute IS NOT NULL
GROUP BY match_minute
ORDER BY match_minute;
