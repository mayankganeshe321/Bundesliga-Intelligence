WITH ratings AS (
    SELECT
        fm.match_id,
        CASE
            WHEN eh.rating_before + 60 > ea.rating_before THEN 'HOME'
            WHEN eh.rating_before + 60 < ea.rating_before THEN 'AWAY'
            ELSE 'NONE'
        END AS favourite,
        CASE
            WHEN fm.home_goals_ft > fm.away_goals_ft THEN 'HOME'
            WHEN fm.home_goals_ft < fm.away_goals_ft THEN 'AWAY'
            ELSE 'DRAW'
        END AS outcome
    FROM bundesliga.fact_match fm
    JOIN bundesliga.elo_rating eh
      ON eh.match_id = fm.match_id
     AND eh.team_id = fm.home_team_id
    JOIN bundesliga.elo_rating ea
      ON ea.match_id = fm.match_id
     AND ea.team_id = fm.away_team_id
    WHERE fm.league_shortcut IN ('bl1', 'bl2')
      AND fm.season_start_year BETWEEN 2019 AND 2025
      AND fm.is_finished = TRUE
)
SELECT
    COUNT(*) AS total_matches,
    COUNT(*) FILTER (WHERE favourite = 'NONE') AS no_favourite,
    COUNT(*) FILTER (WHERE favourite = outcome) AS favourite_wins,
    COUNT(*) FILTER (
        WHERE favourite <> 'NONE' AND outcome = 'DRAW'
    ) AS favourite_draws,
    COUNT(*) FILTER (
        WHERE favourite <> 'NONE'
          AND outcome <> 'DRAW'
          AND favourite <> outcome
    ) AS favourite_losses,
    COUNT(*) FILTER (WHERE favourite <> 'NONE') AS favourite_matches,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE favourite = outcome)
        / NULLIF(COUNT(*) FILTER (WHERE favourite <> 'NONE'), 0),
        2
    ) AS independently_calculated_win_rate
FROM ratings;
