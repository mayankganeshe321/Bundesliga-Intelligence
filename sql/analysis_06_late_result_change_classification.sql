WITH ordered_events AS (
    SELECT
        g.*,
        LAG(g.score_team1) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS previous_team1_score,
        LAG(g.score_team2) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS previous_team2_score
    FROM bundesliga.fact_goal g
    WHERE g.match_minute IS NOT NULL
),
late_events AS (
    SELECT
        *,
        CASE
            WHEN score_team1 = previous_team1_score + 1
             AND score_team2 = previous_team2_score
                THEN 'TEAM1_SCORED'
            WHEN score_team1 = previous_team1_score
             AND score_team2 = previous_team2_score + 1
                THEN 'TEAM2_SCORED'
            ELSE 'NONSTANDARD'
        END AS transition_type
    FROM ordered_events
    WHERE match_minute > 85
),
classified AS (
    SELECT
        *,
        CASE
            WHEN previous_team1_score IS NULL
              OR previous_team2_score IS NULL
                THEN 'NO_PREVIOUS_SCORE'

            WHEN transition_type = 'NONSTANDARD'
                THEN 'NONSTANDARD_TRANSITION'

            WHEN previous_team1_score = previous_team2_score
                THEN 'GOAL_FROM_DRAW_TO_LEAD'

            WHEN score_team1 = score_team2
                THEN 'EQUALISER'

            WHEN (
                previous_team1_score > previous_team2_score
                AND score_team2 > previous_team2_score
            ) OR (
                previous_team2_score > previous_team1_score
                AND score_team1 > previous_team1_score
            )
                THEN 'LEAD_REVERSAL'

            ELSE 'LEAD_EXTENDING_OR_OTHER'
        END AS event_class
    FROM late_events
)
SELECT
    league_shortcut,
    event_class,
    COUNT(*) AS goal_events,
    COUNT(DISTINCT match_id) AS matches
FROM classified
GROUP BY league_shortcut, event_class
ORDER BY league_shortcut, event_class;
