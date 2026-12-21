WITH classified AS (
    SELECT
        league_shortcut,

        CASE
            WHEN home_goals_ht > away_goals_ht THEN
                CASE
                    WHEN home_goals_ft > away_goals_ft THEN 'LEAD_MAINTAINED'
                    WHEN home_goals_ft = away_goals_ft THEN 'LEAD_LOST_DRAW'
                    ELSE 'LEAD_OVERTURNED'
                END

            WHEN away_goals_ht > home_goals_ht THEN
                CASE
                    WHEN away_goals_ft > home_goals_ft THEN 'LEAD_MAINTAINED'
                    WHEN away_goals_ft = home_goals_ft THEN 'LEAD_LOST_DRAW'
                    ELSE 'LEAD_OVERTURNED'
                END
        END AS lead_outcome

    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
      AND home_goals_ht IS NOT NULL
      AND away_goals_ht IS NOT NULL
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL
      AND home_goals_ht <> away_goals_ht
),
summary AS (
    SELECT
        league_shortcut,
        lead_outcome,
        COUNT(*) AS matches
    FROM classified
    GROUP BY league_shortcut, lead_outcome
)
SELECT
    league_shortcut,
    lead_outcome,
    matches,
    SUM(matches) OVER (
        PARTITION BY league_shortcut
    ) AS matches_with_halftime_lead,
    ROUND(
        100.0 * matches /
        SUM(matches) OVER (
            PARTITION BY league_shortcut
        ),
        2
    ) AS percentage
FROM summary
ORDER BY
    league_shortcut,
    CASE lead_outcome
        WHEN 'LEAD_MAINTAINED' THEN 1
        WHEN 'LEAD_LOST_DRAW' THEN 2
        WHEN 'LEAD_OVERTURNED' THEN 3
    END;
