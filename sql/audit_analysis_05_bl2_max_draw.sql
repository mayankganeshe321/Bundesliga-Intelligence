WITH comeback_draws AS (
    SELECT
        m.league_shortcut,
        m.season_start_year,
        m.match_id,
        m.kickoff_utc,
        m.home_team_id,
        ht.team_name AS home_team,
        m.away_team_id,
        at.team_name AS away_team,
        m.home_goals_ht,
        m.away_goals_ht,
        m.home_goals_ft,
        m.away_goals_ft,
        ABS(m.home_goals_ht - m.away_goals_ht) AS halftime_deficit
    FROM bundesliga.fact_match m
    LEFT JOIN bundesliga.dim_team ht
        ON ht.team_id = m.home_team_id
    LEFT JOIN bundesliga.dim_team at
        ON at.team_id = m.away_team_id
    WHERE m.league_shortcut = 'bl2'
      AND m.is_finished = TRUE
      AND m.home_goals_ht IS NOT NULL
      AND m.away_goals_ht IS NOT NULL
      AND m.home_goals_ft IS NOT NULL
      AND m.away_goals_ft IS NOT NULL
      AND (
          (m.home_goals_ht + 2 <= m.away_goals_ht
           AND m.home_goals_ft = m.away_goals_ft)
          OR
          (m.away_goals_ht + 2 <= m.home_goals_ht
           AND m.away_goals_ft = m.home_goals_ft)
      )
)
SELECT *
FROM comeback_draws
WHERE halftime_deficit = (
    SELECT MAX(halftime_deficit)
    FROM comeback_draws
)
ORDER BY kickoff_utc;
