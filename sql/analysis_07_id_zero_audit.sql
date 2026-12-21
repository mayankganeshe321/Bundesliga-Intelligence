SELECT
    COUNT(*) AS id_zero_goal_events,
    COUNT(DISTINCT (league_shortcut, season_start_year)) AS affected_league_seasons,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(goal_getter_name), '') IS NOT NULL
    ) AS id_zero_events_with_names,
    COUNT(*) FILTER (
        WHERE is_penalty = TRUE
    ) AS id_zero_penalty_events,
    COUNT(*) FILTER (
        WHERE is_penalty IS NULL
    ) AS id_zero_missing_penalty_flags
FROM bundesliga.fact_goal
WHERE goal_getter_id = 0;

SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS id_zero_events,
    COUNT(*) FILTER (WHERE is_penalty = TRUE) AS penalty_events,
    COUNT(DISTINCT goal_getter_name) AS distinct_names
FROM bundesliga.fact_goal
WHERE goal_getter_id = 0
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;
