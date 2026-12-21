SELECT
    m.match_id,
    m.league_shortcut,
    m.season_start_year,
    m.home_team_id,
    ht.team_name AS home_team,
    m.away_team_id,
    at.team_name AS away_team,
    m.home_goals_ht,
    m.away_goals_ht,
    m.home_goals_ft,
    m.away_goals_ft,
    m.kickoff_utc
FROM bundesliga.fact_match m
LEFT JOIN bundesliga.dim_team ht ON ht.team_id = m.home_team_id
LEFT JOIN bundesliga.dim_team at ON at.team_id = m.away_team_id
WHERE m.match_id IN (77528, 45545)
ORDER BY m.match_id;
