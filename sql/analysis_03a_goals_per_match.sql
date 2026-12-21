SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS total_matches,
    SUM(home_goals_ft + away_goals_ft) AS total_goals,
    ROUND(
        AVG(home_goals_ft + away_goals_ft)::NUMERIC,
        3
    ) AS goals_per_match,
    ROUND(
        AVG(home_goals_ft)::NUMERIC,
        3
    ) AS home_goals_per_match,
    ROUND(
        AVG(away_goals_ft)::NUMERIC,
        3
    ) AS away_goals_per_match,
    MIN(home_goals_ft + away_goals_ft) AS minimum_goals,
    MAX(home_goals_ft + away_goals_ft) AS maximum_goals
FROM bundesliga.fact_match
WHERE is_finished = TRUE
  AND home_goals_ft IS NOT NULL
  AND away_goals_ft IS NOT NULL
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;
