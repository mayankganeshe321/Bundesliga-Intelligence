SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS matches,
    COUNT(*) FILTER (
        WHERE home_goals_ft > away_goals_ft
    ) AS home_wins,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE home_goals_ft > away_goals_ft
        ) / COUNT(*),
        2
    ) AS home_win_pct,
    COUNT(*) FILTER (
        WHERE home_goals_ft = away_goals_ft
    ) AS draws,
    COUNT(*) FILTER (
        WHERE home_goals_ft < away_goals_ft
    ) AS away_wins
FROM bundesliga.fact_match
WHERE is_finished = TRUE
  AND home_goals_ft IS NOT NULL
  AND away_goals_ft IS NOT NULL
  AND season_start_year BETWEEN 2018 AND 2022
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;
