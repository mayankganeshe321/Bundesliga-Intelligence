WITH late_last AS (
    SELECT DISTINCT ON (g.match_id)
        g.match_id,
        g.goal_id,
        g.match_minute,
        g.score_team1,
        g.score_team2
    FROM bundesliga.fact_goal g
    WHERE g.match_minute > 85
    ORDER BY g.match_id, g.match_minute DESC, g.goal_id DESC
),
mismatches AS (
    SELECT
        m.match_id,
        m.league_shortcut,
        m.home_goals_ft,
        m.away_goals_ft,
        ll.goal_id AS last_late_goal_id,
        ll.match_minute AS last_late_minute,
        ll.score_team1 AS last_late_team1,
        ll.score_team2 AS last_late_team2
    FROM bundesliga.fact_match m
    JOIN late_last ll ON ll.match_id = m.match_id
    WHERE m.league_shortcut = 'bl2'
      AND m.is_finished = TRUE
      AND (
          ll.score_team1 <> m.home_goals_ft
          OR ll.score_team2 <> m.away_goals_ft
      )
)
SELECT
    x.match_id,
    x.home_goals_ft,
    x.away_goals_ft,
    x.last_late_minute,
    x.last_late_team1,
    x.last_late_team2,
    g.goal_id,
    g.match_minute,
    ht.team_name AS home_team,
    at.team_name AS away_team,
    st.team_name AS scoring_team,
    g.score_team1,
    g.score_team2,
    g.is_own_goal,
    g.is_overtime
FROM mismatches x
JOIN bundesliga.fact_goal g ON g.match_id = x.match_id
LEFT JOIN bundesliga.dim_team ht ON ht.team_id = g.home_team_id
LEFT JOIN bundesliga.dim_team at ON at.team_id = g.away_team_id
LEFT JOIN bundesliga.dim_team st ON st.team_id = g.scoring_team_id
ORDER BY x.match_id, g.match_minute NULLS FIRST, g.goal_id;
