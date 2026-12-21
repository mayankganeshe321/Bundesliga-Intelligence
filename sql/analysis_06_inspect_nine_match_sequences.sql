WITH timed_events AS (
    SELECT
        g.goal_id,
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
)
SELECT
    g.league_shortcut,
    g.match_id,
    g.goal_id,
    g.match_minute,
    ht.team_name AS home_team,
    at.team_name AS away_team,
    st.team_name AS scoring_team,
    g.goal_getter_name,
    te.previous_team1_score,
    te.previous_team2_score,
    g.score_team1,
    g.score_team2,
    m.home_goals_ft,
    m.away_goals_ft,
    g.is_own_goal,
    g.is_overtime,
    g.comment
FROM bundesliga.fact_goal g
JOIN bundesliga.fact_match m
    ON m.match_id = g.match_id
LEFT JOIN timed_events te
    ON te.goal_id = g.goal_id
LEFT JOIN bundesliga.dim_team ht
    ON ht.team_id = g.home_team_id
LEFT JOIN bundesliga.dim_team at
    ON at.team_id = g.away_team_id
LEFT JOIN bundesliga.dim_team st
    ON st.team_id = g.scoring_team_id
WHERE g.match_id IN (
    19901, 55349, 55463, 64059, 66924,
    77263, 19469, 59306, 59348
)
ORDER BY
    g.match_id,
    g.match_minute NULLS LAST,
    g.goal_id;
