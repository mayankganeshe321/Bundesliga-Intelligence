-- =========================================================
-- ANALYSIS 05: ELO FAVOURITE WIN RATE
-- TEST PERIOD: 2019-2025
-- =========================================================

WITH match_ratings AS (
    SELECT
        fm.match_id,
        fm.league_shortcut,
        fm.season_start_year,
        eh.rating_before + 60.0 AS adjusted_home_elo,
        ea.rating_before AS away_elo,

        CASE
            WHEN eh.rating_before + 60.0 > ea.rating_before
                THEN 'HOME'
            WHEN eh.rating_before + 60.0 < ea.rating_before
                THEN 'AWAY'
            ELSE 'NO_FAVOURITE'
        END AS favourite,

        CASE
            WHEN fm.home_goals_ft > fm.away_goals_ft THEN 'HOME'
            WHEN fm.home_goals_ft < fm.away_goals_ft THEN 'AWAY'
            ELSE 'DRAW'
        END AS actual_outcome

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
),

summary AS (
    SELECT
        CASE
            WHEN GROUPING(league_shortcut) = 1 THEN 'ALL LEAGUES'
            ELSE league_shortcut
        END AS league,

        CASE
            WHEN GROUPING(season_start_year) = 1 THEN 'OVERALL'
            ELSE season_start_year::TEXT
        END AS season,

        COUNT(*) AS total_matches,

        COUNT(*) FILTER (
            WHERE favourite <> 'NO_FAVOURITE'
        ) AS matches_with_favourite,

        COUNT(*) FILTER (
            WHERE favourite = 'NO_FAVOURITE'
        ) AS matches_without_favourite,

        COUNT(*) FILTER (
            WHERE favourite = 'HOME'
        ) AS home_favourites,

        COUNT(*) FILTER (
            WHERE favourite = 'AWAY'
        ) AS away_favourites,

        COUNT(*) FILTER (
            WHERE favourite = actual_outcome
        ) AS favourite_wins,

        COUNT(*) FILTER (
            WHERE favourite <> 'NO_FAVOURITE'
              AND actual_outcome = 'DRAW'
        ) AS favourite_draws

    FROM match_ratings

    GROUP BY GROUPING SETS (
        (league_shortcut, season_start_year),
        ()
    )
)

SELECT
    league,
    season,
    total_matches,
    matches_with_favourite,
    matches_without_favourite,
    home_favourites,
    away_favourites,
    favourite_wins,
    favourite_draws,

    ROUND(
        100.0 * favourite_wins /
        NULLIF(matches_with_favourite, 0),
        2
    ) AS favourite_win_rate_pct

FROM summary

ORDER BY
    CASE WHEN league = 'ALL LEAGUES' THEN 1 ELSE 0 END,
    league,
    season;
