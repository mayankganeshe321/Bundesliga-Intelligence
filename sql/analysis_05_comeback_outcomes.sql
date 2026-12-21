WITH comeback_candidates AS (
    SELECT
        league_shortcut,
        CASE
            WHEN home_goals_ht + 2 <= away_goals_ht THEN
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 'COMEBACK_WIN'
                    WHEN home_goals_ft = away_goals_ft THEN 'COMEBACK_DRAW'
                    ELSE 'COMEBACK_LOSS'
                END

            WHEN away_goals_ht + 2 <= home_goals_ht THEN
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 'COMEBACK_WIN'
                    WHEN away_goals_ft = home_goals_ft THEN 'COMEBACK_DRAW'
                    ELSE 'COMEBACK_LOSS'
                END
        END AS comeback_outcome
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
      AND home_goals_ht IS NOT NULL
      AND away_goals_ht IS NOT NULL
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL
      AND (
          home_goals_ht + 2 <= away_goals_ht
          OR away_goals_ht + 2 <= home_goals_ht
      )
)
SELECT
    league_shortcut,
    comeback_outcome,
    COUNT(*) AS matches,
    SUM(COUNT(*)) OVER (
        PARTITION BY league_shortcut
    ) AS total_2plus_deficit_matches,
    ROUND(
        100.0 * COUNT(*) /
        SUM(COUNT(*)) OVER (
            PARTITION BY league_shortcut
        ),
        2
    ) AS percentage
FROM comeback_candidates
GROUP BY league_shortcut, comeback_outcome
ORDER BY
    league_shortcut,
    CASE comeback_outcome
        WHEN 'COMEBACK_WIN' THEN 1
        WHEN 'COMEBACK_DRAW' THEN 2
        WHEN 'COMEBACK_LOSS' THEN 3
    END;
