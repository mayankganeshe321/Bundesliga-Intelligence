WITH candidates AS (
    SELECT
        m.league_shortcut,
        m.season_start_year,
        m.match_id,
        m.kickoff_utc,
        m.home_team_id,
        m.away_team_id,
        m.home_goals_ht,
        m.away_goals_ht,
        m.home_goals_ft,
        m.away_goals_ft,

        CASE
            WHEN m.home_goals_ht < m.away_goals_ht
                THEN m.home_team_id
            ELSE m.away_team_id
        END AS comeback_team_id,

        CASE
            WHEN m.home_goals_ht < m.away_goals_ht
                THEN m.away_team_id
            ELSE m.home_team_id
        END AS halftime_leader_id,

        ABS(m.home_goals_ht - m.away_goals_ht) AS halftime_deficit,

        CASE
            WHEN m.home_goals_ft = m.away_goals_ft
                THEN 'COMEBACK_DRAW'
            ELSE 'COMEBACK_WIN'
        END AS comeback_outcome

    FROM bundesliga.fact_match m
    WHERE m.is_finished = TRUE
      AND m.home_goals_ht IS NOT NULL
      AND m.away_goals_ht IS NOT NULL
      AND m.home_goals_ft IS NOT NULL
      AND m.away_goals_ft IS NOT NULL
      AND (
          (
              m.home_goals_ht + 2 <= m.away_goals_ht
              AND m.home_goals_ft >= m.away_goals_ft
          )
          OR
          (
              m.away_goals_ht + 2 <= m.home_goals_ht
              AND m.away_goals_ft >= m.home_goals_ft
          )
      )
)
SELECT
    c.league_shortcut,
    c.season_start_year,
    c.match_id,
    c.kickoff_utc,
    ct.team_name AS comeback_team,
    lt.team_name AS halftime_leader,
    c.home_goals_ht || '-' || c.away_goals_ht AS halftime_score,
    c.home_goals_ft || '-' || c.away_goals_ft AS fulltime_score,
    c.halftime_deficit,
    c.comeback_outcome,
    ROW_NUMBER() OVER (
        PARTITION BY c.comeback_outcome
        ORDER BY c.halftime_deficit DESC, c.kickoff_utc
    ) AS outcome_rank
FROM candidates c
JOIN bundesliga.dim_team ct
    ON ct.team_id = c.comeback_team_id
JOIN bundesliga.dim_team lt
    ON lt.team_id = c.halftime_leader_id
ORDER BY
    CASE c.comeback_outcome
        WHEN 'COMEBACK_WIN' THEN 1
        ELSE 2
    END,
    c.halftime_deficit DESC,
    c.kickoff_utc
LIMIT 30;
