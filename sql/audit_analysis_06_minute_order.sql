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
        ) AS previous_team2_score
    FROM bundesliga.fact_goal g
    WHERE g.match_minute IS NOT NULL
),
transitions AS (
    SELECT
        *,
        score_team1 - COALESCE(previous_team1_score, 0) AS delta_team1,
        score_team2 - COALESCE(previous_team2_score, 0) AS delta_team2
    FROM ordered
)
SELECT
    m.league_shortcut,
    COUNT(*) AS events_with_minutes,
    COUNT(*) FILTER (
        WHERE delta_team1 = 1 AND delta_team2 = 0
    ) AS team1_increment,
    COUNT(*) FILTER (
        WHERE delta_team1 = 0 AND delta_team2 = 1
    ) AS team2_increment,
    COUNT(*) FILTER (
        WHERE delta_team1 <> 1
          AND delta_team2 <> 0
          AND NOT (delta_team1 = 0 AND delta_team2 = 1)
    ) AS nonstandard_transitions,
    COUNT(*) FILTER (
        WHERE delta_team1 < 0 OR delta_team2 < 0
    ) AS score_decreases,
    COUNT(*) FILTER (
        WHERE delta_team1 > 1 OR delta_team2 > 1
    ) AS multi_goal_jumps
FROM transitions t
JOIN bundesliga.fact_match m ON m.match_id = t.match_id
GROUP BY m.league_shortcut
ORDER BY m.league_shortcut;
