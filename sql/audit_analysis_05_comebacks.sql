WITH candidates AS (
    SELECT
        league_shortcut,
        ABS(home_goals_ht - away_goals_ht) AS deficit,

        CASE
            -- Home team was trailing at half-time
            WHEN home_goals_ht < away_goals_ht THEN
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 'COMEBACK_WIN'
                    WHEN home_goals_ft = away_goals_ft THEN 'COMEBACK_DRAW'
                    ELSE 'COMEBACK_LOSS'
                END

            -- Away team was trailing at half-time
            WHEN away_goals_ht < home_goals_ht THEN
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 'COMEBACK_WIN'
                    WHEN away_goals_ft = home_goals_ft THEN 'COMEBACK_DRAW'
                    ELSE 'COMEBACK_LOSS'
                END
        END AS outcome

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
),
summary AS (
    SELECT
        league_shortcut,
        COUNT(*) AS total_candidates,
        COUNT(*) FILTER (WHERE outcome = 'COMEBACK_WIN') AS comeback_wins,
        COUNT(*) FILTER (WHERE outcome = 'COMEBACK_DRAW') AS comeback_draws,
        COUNT(*) FILTER (WHERE outcome = 'COMEBACK_LOSS') AS comeback_losses,
        MAX(deficit) FILTER (WHERE outcome = 'COMEBACK_WIN') AS max_win_deficit,
        MAX(deficit) FILTER (WHERE outcome = 'COMEBACK_DRAW') AS max_draw_deficit
    FROM candidates
    GROUP BY league_shortcut
)
SELECT
    *,
    comeback_wins + comeback_draws + comeback_losses AS classified_total,
    CASE
        WHEN league_shortcut = 'bl1'
         AND total_candidates = 924
         AND comeback_wins = 19
         AND comeback_draws = 58
         AND comeback_losses = 847
         AND max_win_deficit = 3
         AND max_draw_deficit = 4
        THEN 'PASS'

        WHEN league_shortcut = 'bl2'
         AND total_candidates = 735
         AND comeback_wins = 22
         AND comeback_draws = 46
         AND comeback_losses = 667
         AND max_win_deficit = 2
         AND max_draw_deficit = 3
        THEN 'PASS'

        ELSE 'FAIL'
    END AS audit_status
FROM summary
ORDER BY league_shortcut;
