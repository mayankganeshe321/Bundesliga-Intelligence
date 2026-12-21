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
            WHEN delta_team1 = 1 AND delta_team2 = 0 THEN 'TEAM1_GOAL'
            WHEN delta_team1 = 0 AND delta_team2 = 1 THEN 'TEAM2_GOAL'
            ELSE 'INVALID_TRANSITION'
        END AS transition_type,
        CASE
            WHEN delta_team1 = 1 AND delta_team2 = 0
                 AND scoring_team_id = home_team_id THEN 'MATCH'
            WHEN delta_team1 = 0 AND delta_team2 = 1
                 AND scoring_team_id = away_team_id THEN 'MATCH'
            WHEN scoring_team_id IS NULL THEN 'UNKNOWN'
            ELSE 'MISMATCH'
        END AS scorer_check
    FROM transitions t
)
SELECT
    m.league_shortcut,
    c.match_id,
    c.goal_id,
    c.event_number,
    c.match_minute,
    ht.team_name AS home_team,
    at.team_name AS away_team,
    st.team_name AS scoring_team,
    c.prior_team1,
    c.prior_team2,
    c.score_team1,
    c.score_team2,
    c.delta_team1,
    c.delta_team2,
    c.transition_type,
    c.scorer_check,
    c.is_own_goal,
    c.is_overtime
FROM classified c
JOIN bundesliga.fact_match m ON m.match_id = c.match_id
LEFT JOIN bundesliga.dim_team ht ON ht.team_id = c.home_team_id
LEFT JOIN bundesliga.dim_team at ON at.team_id = c.away_team_id
LEFT JOIN bundesliga.dim_team st ON st.team_id = c.scoring_team_id
WHERE
    c.transition_type = 'INVALID_TRANSITION'
    OR (
        c.transition_type IN ('TEAM1_GOAL', 'TEAM2_GOAL')
        AND c.scorer_check = 'MISMATCH'
    )
ORDER BY
    m.league_shortcut,
    c.match_id,
    c.goal_id
LIMIT 100;
