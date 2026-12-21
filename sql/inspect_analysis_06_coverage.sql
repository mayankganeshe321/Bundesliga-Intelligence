SELECT
    m.league_shortcut,
    COUNT(*) AS total_goal_events,
    COUNT(*) FILTER (WHERE g.match_minute IS NULL) AS missing_minutes,
    COUNT(*) FILTER (WHERE g.match_minute > 85) AS events_after_85,
    COUNT(*) FILTER (WHERE g.match_minute > 90) AS events_after_90,
    COUNT(*) FILTER (WHERE g.is_overtime = TRUE) AS overtime_events,
    COUNT(*) FILTER (
        WHERE g.match_minute > 85 AND g.is_overtime = TRUE
    ) AS after_85_overtime_events
FROM bundesliga.fact_goal g
JOIN bundesliga.fact_match m ON m.match_id = g.match_id
GROUP BY m.league_shortcut
ORDER BY m.league_shortcut;
