SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS total_matches,
    COUNT(*) FILTER (WHERE is_finished = TRUE) AS finished_matches,
    COUNT(*) FILTER (
        WHERE is_finished = TRUE
        AND home_goals_ft IS NOT NULL
        AND away_goals_ft IS NOT NULL
    ) AS valid_finished_matches
FROM bundesliga.fact_match
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;
