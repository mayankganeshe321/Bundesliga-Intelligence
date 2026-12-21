SELECT
    COUNT(*) AS total_records,

    COUNT(*) FILTER (
        WHERE matches_played = 5
    ) AS complete_five_match_windows,

    COUNT(*) FILTER (
        WHERE matches_played < 5
    ) AS partial_windows,

    MIN(rolling_points) AS minimum_points,
    MAX(rolling_points) AS maximum_points,

    MIN(rolling_points_per_match) AS minimum_ppm,
    MAX(rolling_points_per_match) AS maximum_ppm,

    COUNT(*) FILTER (
        WHERE rolling_points < 0 OR rolling_points > 15
    ) AS invalid_point_records

FROM (
    SELECT
        COUNT(*) OVER w AS matches_played,
        SUM(
            CASE
                WHEN result = 'WIN' THEN 3
                WHEN result = 'DRAW' THEN 1
                ELSE 0
            END
        ) OVER w AS rolling_points,

        ROUND(
            SUM(
                CASE
                    WHEN result = 'WIN' THEN 3
                    WHEN result = 'DRAW' THEN 1
                    ELSE 0
                END
            ) OVER w::NUMERIC
            / COUNT(*) OVER w,
            2
        ) AS rolling_points_per_match

    FROM bundesliga.fact_team_match

    WHERE result IN ('WIN', 'DRAW', 'LOSS')

    WINDOW w AS (
        PARTITION BY league_shortcut, season_start_year, team_id
        ORDER BY kickoff_utc, matchday NULLS LAST, match_id
        ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
    )
) q;
