WITH classified AS (
    SELECT
        league_shortcut,
        season_start_year,

        CASE
            WHEN home_goals_ht > away_goals_ht THEN 'HOME_LEADING'
            WHEN home_goals_ht = away_goals_ht THEN 'HT_DRAW'
            ELSE 'AWAY_LEADING'
        END AS halftime_state,

        CASE
            WHEN home_goals_ft > away_goals_ft THEN 'HOME_WIN'
            WHEN home_goals_ft = away_goals_ft THEN 'FT_DRAW'
            ELSE 'AWAY_WIN'
        END AS fulltime_result

    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
      AND home_goals_ht IS NOT NULL
      AND away_goals_ht IS NOT NULL
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL
)
SELECT
    league_shortcut,
    halftime_state,
    fulltime_result,
    COUNT(*) AS matches,
    ROUND(
        100.0 * COUNT(*) /
        SUM(COUNT(*)) OVER (
            PARTITION BY league_shortcut, halftime_state
        ),
        2
    ) AS percentage_within_halftime_state
FROM classified
GROUP BY
    league_shortcut,
    halftime_state,
    fulltime_result
ORDER BY
    league_shortcut,
    CASE halftime_state
        WHEN 'HOME_LEADING' THEN 1
        WHEN 'HT_DRAW' THEN 2
        WHEN 'AWAY_LEADING' THEN 3
    END,
    fulltime_result;
