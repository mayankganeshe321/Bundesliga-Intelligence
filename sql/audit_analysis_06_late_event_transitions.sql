WITH ordered_events AS (
    SELECT
        g.match_id,
        g.league_shortcut,
        g.goal_id,
        g.match_minute,
        g.scoring_team_id,
        g.is_own_goal,
        g.score_team1,
        g.score_team2,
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
    SELECT *,
        CASE
            WHEN previous_team1_score IS NULL
              OR previous_team2_score IS NULL
                THEN 'NO_PREVIOUS_SCORE'
            WHEN score_team1 = previous_team1_score + 1
             AND score_team2 = previous_team2_score
                THEN 'TEAM1_INCREMENT'
            WHEN score_team1 = previous_team1_score
             AND score_team2 = previous_team2_score + 1
                THEN 'TEAM2_INCREMENT'
            WHEN score_team1 = previous_team1_score
             AND score_team2 = previous_team2_score
                THEN 'NO_SCORE_CHANGE'
            ELSE 'NONSTANDARD_TRANSITION'
        END AS transition_status
    FROM ordered_events
    WHERE match_minute > 85
)
SELECT
    league_shortcut,
    COUNT(*) AS late_events,
    COUNT(*) FILTER (
        WHERE transition_status = 'TEAM1_INCREMENT'
    ) AS team1_increments,
    COUNT(*) FILTER (
        WHERE transition_status = 'TEAM2_INCREMENT'
    ) AS team2_increments,
    COUNT(*) FILTER (
        WHERE transition_status = 'NO_SCORE_CHANGE'
    ) AS no_score_change,
    COUNT(*) FILTER (
        WHERE transition_status = 'NONSTANDARD_TRANSITION'
    ) AS nonstandard_transitions,
    COUNT(*) FILTER (
        WHERE transition_status = 'NO_PREVIOUS_SCORE'
    ) AS no_previous_score
FROM late_events
GROUP BY league_shortcut
ORDER BY league_shortcut;
