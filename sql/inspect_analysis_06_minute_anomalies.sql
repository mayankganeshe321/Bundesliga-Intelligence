WITH ordered AS (
    SELECT
        g.*,
        LAG(g.score_team1) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS previous_team1_score,
        LAG(g.score_team2) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS previous_team2_score,
        LAG(g.match_minute) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS previous_minute
    FROM bundesliga.fact_goal g
    WHERE g.match_minute IS NOT NULL
),
classified AS (
    SELECT
        *,
        score_team1 - COALESCE(previous_team1_score, 0) AS delta_team1,
        score_team2 - COALESCE(previous_team2_score, 0) AS delta_team2
    FROM ordered
)
SELECT
    m.league_shortcut,
    c.match_id,
    c.goal_id,
    c.match_minute,
    c.previous_minute,
    ht.team_name AS home_team,
    at.team_name AS away_team,
    st.team_name AS scoring_team,
    c.previous_team1_score,
    c.previous_team2_score,
    c.score_team1,
    c.score_team2,
    c.delta_team1,
    c.delta_team2,
    c.is_own_goal,
    c.is_overtime
FROM classified c
JOIN bundesliga.fact_match m ON m.match_id = c.match_id
LEFT JOIN bundesliga.dim_team ht ON ht.team_id = c.home_team_id
LEFT JOIN bundesliga.dim_team at ON at.team_id = c.away_team_id
LEFT JOIN bundesliga.dim_team st ON st.team_id = c.scoring_team_id
WHERE
    (c.delta_team1 < 0 OR c.delta_team2 < 0)
    OR (c.delta_team1 > 1 OR c.delta_team2 > 1)
    OR (
        c.delta_team1 NOT IN (0, 1)
        OR c.delta_team2 NOT IN (0, 1)
    )
ORDER BY m.league_shortcut, c.match_id, c.match_minute, c.goal_id
LIMIT 50;
