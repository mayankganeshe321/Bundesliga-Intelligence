WITH classified AS (
    SELECT
        league_shortcut,
        CASE
            WHEN home_goals_ht > away_goals_ht
             AND home_goals_ft > away_goals_ft
                THEN 'LEAD_MAINTAINED'
            WHEN home_goals_ht > away_goals_ht
             AND home_goals_ft = away_goals_ft
                THEN 'LEAD_LOST_DRAW'
            WHEN home_goals_ht > away_goals_ht
             AND home_goals_ft < away_goals_ft
                THEN 'LEAD_OVERTURNED'

            WHEN away_goals_ht > home_goals_ht
             AND away_goals_ft > home_goals_ft
                THEN 'LEAD_MAINTAINED'
            WHEN away_goals_ht > home_goals_ht
             AND away_goals_ft = home_goals_ft
                THEN 'LEAD_LOST_DRAW'
            WHEN away_goals_ht > home_goals_ht
             AND away_goals_ft < home_goals_ft
                THEN 'LEAD_OVERTURNED'
        END AS lead_outcome
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
      AND home_goals_ht IS NOT NULL
      AND away_goals_ht IS NOT NULL
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL
),
audit AS (
    SELECT
        league_shortcut,
        COUNT(*) FILTER (
            WHERE lead_outcome IS NOT NULL
        ) AS matches_with_halftime_lead,
        COUNT(*) FILTER (
            WHERE lead_outcome = 'LEAD_MAINTAINED'
        ) AS maintained,
        COUNT(*) FILTER (
            WHERE lead_outcome = 'LEAD_LOST_DRAW'
        ) AS lost_draw,
        COUNT(*) FILTER (
            WHERE lead_outcome = 'LEAD_OVERTURNED'
        ) AS overturned
    FROM classified
    GROUP BY league_shortcut
)
SELECT
    *,
    maintained + lost_draw + overturned AS classified_total,
    ROUND(
        100.0 * maintained /
        NULLIF(matches_with_halftime_lead, 0), 2
    ) AS maintained_pct,
    ROUND(
        100.0 * lost_draw /
        NULLIF(matches_with_halftime_lead, 0), 2
    ) AS lost_draw_pct,
    ROUND(
        100.0 * overturned /
        NULLIF(matches_with_halftime_lead, 0), 2
    ) AS overturned_pct,
    CASE
        WHEN league_shortcut = 'bl1'
         AND matches_with_halftime_lead = 3002
         AND maintained = 2266
         AND lost_draw = 492
         AND overturned = 244
        THEN 'PASS'

        WHEN league_shortcut = 'bl2'
         AND matches_with_halftime_lead = 2742
         AND maintained = 1967
         AND lost_draw = 555
         AND overturned = 220
        THEN 'PASS'

        ELSE 'FAIL'
    END AS audit_status
FROM audit
ORDER BY league_shortcut;
