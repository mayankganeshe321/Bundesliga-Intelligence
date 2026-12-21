SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS total_goal_events,
    COUNT(DISTINCT goal_getter_id) AS distinct_scorer_ids,
    COUNT(*) FILTER (
        WHERE goal_getter_id IS NULL
    ) AS missing_scorer_ids,
    COUNT(*) FILTER (
        WHERE goal_getter_name IS NULL
           OR BTRIM(goal_getter_name) = ''
    ) AS missing_scorer_names,
    COUNT(*) FILTER (
        WHERE is_penalty IS NULL
    ) AS missing_penalty_flags,
    COUNT(*) FILTER (
        WHERE is_penalty = TRUE
    ) AS penalty_events
FROM bundesliga.fact_goal
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;
