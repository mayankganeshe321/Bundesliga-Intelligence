WITH audit AS (
    SELECT
        league_shortcut,
        season_start_year,
        COUNT(*) AS total_matches,
        COUNT(*) FILTER (WHERE home_goals_ft > away_goals_ft) AS home_wins,
        COUNT(*) FILTER (WHERE home_goals_ft = away_goals_ft) AS draws,
        COUNT(*) FILTER (WHERE home_goals_ft < away_goals_ft) AS away_wins,
        COUNT(*) FILTER (
            WHERE home_goals_ft IS NULL OR away_goals_ft IS NULL
        ) AS missing_scores
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
    GROUP BY league_shortcut, season_start_year
)
SELECT
    *,
    home_wins + draws + away_wins AS classified_matches,
    total_matches - (home_wins + draws + away_wins) AS unclassified_matches,
    ROUND(
        100.0 * (home_wins + draws + away_wins) / NULLIF(total_matches, 0),
        2
    ) AS classified_pct,
    CASE
        WHEN total_matches = 306
         AND home_wins + draws + away_wins = total_matches
         AND missing_scores = 0
        THEN 'PASS'
        ELSE 'FAIL'
    END AS audit_status
FROM audit
ORDER BY league_shortcut, season_start_year;
