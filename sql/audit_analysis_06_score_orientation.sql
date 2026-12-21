SELECT
    g.match_id,
    g.goal_id,
    g.home_team_id AS goal_home_id,
    ht.team_name AS goal_home_team,
    g.away_team_id AS goal_away_id,
    at.team_name AS goal_away_team,
    m.home_team_id AS match_home_id,
    m.away_team_id AS match_away_id,
    g.scoring_team_id,
    st.team_name AS scoring_team,
    g.match_minute,
    g.score_team1,
    g.score_team2,
    g.is_overtime
FROM bundesliga.fact_goal g
JOIN bundesliga.fact_match m ON m.match_id = g.match_id
LEFT JOIN bundesliga.dim_team ht ON ht.team_id = g.home_team_id
LEFT JOIN bundesliga.dim_team at ON at.team_id = g.away_team_id
LEFT JOIN bundesliga.dim_team st ON st.team_id = g.scoring_team_id
WHERE g.match_id IN (9998, 10004, 10005, 10008, 10015, 10024)
ORDER BY g.match_id, g.match_minute, g.goal_id;
