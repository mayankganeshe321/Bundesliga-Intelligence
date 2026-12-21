WITH ordered AS (
    SELECT
        g.*,
        ROW_NUMBER() OVER (
            PARTITION BY g.match_id
            ORDER BY g.goal_id
        ) AS event_number,
        LAG(g.score_team1) OVER (
            PARTITION BY g.match_id
            ORDER BY g.goal_id
        ) AS previous_team1_score,
        LAG(g.score_team2) OVER (
            PARTITION BY g.match_id
            ORDER BY g.goal_id
        ) AS previous_team2_score
    FROM bundesliga.fact_goal g
),
transitions AS (
    SELECT
        o.*,
        COALESCE(previous_team1_score, 0) AS prior_team1,
        COALESCE(previous_team2_score, 0) AS prior_team2,
        score_team1 - COALESCE(previous_team1_score, 0) AS delta_team1,
        score_team2 - COALESCE(previous_team2_score, 0) AS delta_team2
    FROM ordered o
),
classified AS (
    SELECT
        t.*,
        CASE
            WHEN delta_team1 = 1 AND delta_team2 = 0
                THEN 'TEAM1_GOAL'
            WHEN delta_team1 = 0 AND delta_team2 = 1
                THEN 'TEAM2_GOAL'
            ELSE 'INVALID_OR_NONSTANDARD_TRANSITION'
        END AS transition_type,
        CASE
            WHEN delta_team1 = 1 AND delta_team2 = 0
                 AND scoring_team_id = home_team_id
                THEN 'MATCH'
            WHEN delta_team1 = 0 AND delta_team2 = 1
                 AND scoring_team_id = away_team_id
                THEN 'MATCH'
            WHEN scoring_team_id IS NULL
                THEN 'UNKNOWN_SCORING_TEAM'
            ELSE 'MISMATCH'
        END AS scoring_team_check
    FROM transitions t
)
SELECT
    m.league_shortcut,
    COUNT(*) AS total_events,
    COUNT(*) FILTER (
        WHERE transition_type = 'TEAM1_GOAL'
    ) AS team1_goal_transitions,
    COUNT(*) FILTER (
        WHERE transition_type = 'TEAM2_GOAL'
    ) AS team2_goal_transitions,
    COUNT(*) FILTER (
        WHERE transition_type = 'INVALID_OR_NONSTANDARD_TRANSITION'
    ) AS invalid_transitions,
    COUNT(*) FILTER (
        WHERE scoring_team_check = 'MATCH'
    ) AS scoring_team_matches,
    COUNT(*) FILTER (
        WHERE scoring_team_check = 'MISMATCH'
    ) AS scoring_team_mismatches,
    COUNT(*) FILTER (
        WHERE scoring_team_check = 'UNKNOWN_SCORING_TEAM'
    ) AS unknown_scoring_team
FROM classified c
JOIN bundesliga.fact_match m ON m.match_id = c.match_id
GROUP BY m.league_shortcut
ORDER BY m.league_shortcut;
