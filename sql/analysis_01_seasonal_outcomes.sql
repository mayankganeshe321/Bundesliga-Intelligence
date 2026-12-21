WITH seasonal_results AS (
    SELECT
        league_shortcut,
        season_start_year,
        COUNT(*) AS total_matches,

        COUNT(*) FILTER (
            WHERE home_goals_ft > away_goals_ft
        ) AS home_wins,

        COUNT(*) FILTER (
            WHERE home_goals_ft = away_goals_ft
        ) AS draws,

        COUNT(*) FILTER (
            WHERE home_goals_ft < away_goals_ft
        ) AS away_wins

    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
      AND home_goals_ft IS NOT NULL
      AND away_goals_ft IS NOT NULL

    GROUP BY league_shortcut, season_start_year
),
seasonal_rates AS (
    SELECT
        *,
        ROUND(100.0 * home_wins / total_matches, 2) AS home_win_pct,
        ROUND(100.0 * draws / total_matches, 2) AS draw_pct,
        ROUND(100.0 * away_wins / total_matches, 2) AS away_win_pct
    FROM seasonal_results
)
SELECT
    league_shortcut,
    season_start_year,
    total_matches,
    home_wins,
    home_win_pct,
    draws,
    draw_pct,
    away_wins,
    away_win_pct,

    RANK() OVER (
        PARTITION BY league_shortcut
        ORDER BY home_wins::NUMERIC / total_matches ASC
    ) AS home_win_rate_rank

FROM seasonal_rates
ORDER BY league_shortcut, season_start_year;
