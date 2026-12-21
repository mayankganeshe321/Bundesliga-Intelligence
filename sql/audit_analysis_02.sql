SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS matches,
    COUNT(*) FILTER (WHERE home_goals_ft > away_goals_ft) AS home_wins,
    COUNT(*) FILTER (WHERE home_goals_ft = away_goals_ft) AS draws,
    COUNT(*) FILTER (WHERE home_goals_ft < away_goals_ft) AS away_wins,
    COUNT(*) FILTER (
        WHERE home_goals_ft IS NULL OR away_goals_ft IS NULL
    ) AS missing_scores,
    CASE
        WHEN COUNT(*) = 306
         AND COUNT(*) FILTER (
             WHERE home_goals_ft > away_goals_ft
                OR home_goals_ft = away_goals_ft
                OR home_goals_ft < away_goals_ft
         ) = 306
         AND COUNT(*) FILTER (
             WHERE home_goals_ft IS NULL OR away_goals_ft IS NULL
         ) = 0
        THEN 'PASS'
        ELSE 'FAIL'
    END AS audit_status
FROM bundesliga.fact_match
WHERE is_finished = TRUE
  AND season_start_year BETWEEN 2018 AND 2022
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;
