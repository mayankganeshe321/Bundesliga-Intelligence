SELECT
    league_shortcut,
    COUNT(*) AS total_matches,
    COUNT(*) FILTER (
        WHERE home_goals_ht IS NOT NULL
          AND away_goals_ht IS NOT NULL
    ) AS matches_with_ht_scores,
    COUNT(*) FILTER (
        WHERE home_goals_ht IS NULL
           OR away_goals_ht IS NULL
    ) AS missing_ht_scores,
    COUNT(*) FILTER (
        WHERE home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
    ) AS matches_with_ft_scores,
    COUNT(*) FILTER (
        WHERE home_goals_ht IS NOT NULL
          AND away_goals_ht IS NOT NULL
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
    ) AS complete_ht_ft_matches,
    COUNT(*) FILTER (
        WHERE home_goals_ht > home_goals_ft
           OR away_goals_ht > away_goals_ft
    ) AS ht_score_exceeds_ft
FROM bundesliga.fact_match
WHERE is_finished = TRUE
GROUP BY league_shortcut
ORDER BY league_shortcut;
