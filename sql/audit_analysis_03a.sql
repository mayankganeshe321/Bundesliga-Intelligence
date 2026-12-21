SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS matches,
    COUNT(*) FILTER (
        WHERE home_goals_ft IS NULL OR away_goals_ft IS NULL
    ) AS missing_scores,
    SUM(home_goals_ft) AS home_goals,
    SUM(away_goals_ft) AS away_goals,
    SUM(home_goals_ft + away_goals_ft) AS total_goals,
    COUNT(*) FILTER (
        WHERE home_goals_ft < 0 OR away_goals_ft < 0
    ) AS invalid_scores,
    CASE
        WHEN COUNT(*) = 306
         AND COUNT(*) FILTER (
             WHERE home_goals_ft IS NULL OR away_goals_ft IS NULL
         ) = 0
         AND COUNT(*) FILTER (
             WHERE home_goals_ft < 0 OR away_goals_ft < 0
         ) = 0
        THEN 'PASS'
        ELSE 'FAIL'
    END AS audit_status
FROM bundesliga.fact_match
WHERE is_finished = TRUE
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;
