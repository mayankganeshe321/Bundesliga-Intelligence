SELECT
    league_shortcut,
    season_start_year,
    match_id,
    kickoff_utc,
    home_team_id,
    away_team_id,
    home_goals_ht,
    away_goals_ht,
    home_goals_ft,
    away_goals_ft,
    ABS(home_goals_ht - away_goals_ht) AS halftime_deficit,
    CASE
        WHEN home_goals_ht + 2 <= away_goals_ht
         AND home_goals_ft > away_goals_ft
            THEN 'HOME_COMEBACK_WIN'

        WHEN away_goals_ht + 2 <= home_goals_ht
         AND away_goals_ft > home_goals_ft
            THEN 'AWAY_COMEBACK_WIN'

        WHEN home_goals_ht + 2 <= away_goals_ht
         AND home_goals_ft = away_goals_ft
            THEN 'HOME_COMEBACK_DRAW'

        WHEN away_goals_ht + 2 <= home_goals_ht
         AND away_goals_ft = home_goals_ft
            THEN 'AWAY_COMEBACK_DRAW'
    END AS comeback_outcome
FROM bundesliga.fact_match
WHERE is_finished = TRUE
  AND home_goals_ht IS NOT NULL
  AND away_goals_ht IS NOT NULL
  AND home_goals_ft IS NOT NULL
  AND away_goals_ft IS NOT NULL
  AND (
      (home_goals_ht + 2 <= away_goals_ht)
      OR
      (away_goals_ht + 2 <= home_goals_ht)
  )
ORDER BY halftime_deficit DESC, kickoff_utc;
