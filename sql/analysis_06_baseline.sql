EXPLAIN (ANALYZE, BUFFERS, VERBOSE, FORMAT TEXT)

WITH team_matches AS (
    SELECT
        league_shortcut,
        season_start_year,
        team_id,
        match_id,
        kickoff_utc,
        matchday,
        result,
        CASE
            WHEN result = 'WIN' THEN 3
            WHEN result = 'DRAW' THEN 1
            ELSE 0
        END AS points
    FROM bundesliga.fact_team_match
    WHERE result IN ('WIN', 'DRAW', 'LOSS')
),

rolling_form AS (
    SELECT
        *,
        COUNT(*) OVER five_matches AS matches_played,
        COUNT(*) FILTER (WHERE result = 'WIN')
            OVER five_matches AS wins,
        COUNT(*) FILTER (WHERE result = 'DRAW')
            OVER five_matches AS draws,
        COUNT(*) FILTER (WHERE result = 'LOSS')
            OVER five_matches AS losses,
        SUM(points) OVER five_matches AS rolling_points
    FROM team_matches
    WINDOW five_matches AS (
        PARTITION BY league_shortcut, season_start_year, team_id
        ORDER BY kickoff_utc, matchday NULLS LAST, match_id
        ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
    )
)

SELECT
    rf.league_shortcut,
    rf.season_start_year,
    t.team_name,
    rf.match_id,
    rf.matchday,
    rf.kickoff_utc,
    rf.matches_played,
    rf.wins,
    rf.draws,
    rf.losses,
    rf.rolling_points,
    ROUND(
        rf.rolling_points::NUMERIC
        / NULLIF(rf.matches_played, 0),
        2
    ) AS rolling_points_per_match
FROM rolling_form rf
JOIN bundesliga.dim_team t
    ON t.team_id = rf.team_id
ORDER BY
    rf.league_shortcut,
    rf.season_start_year,
    t.team_name,
    rf.kickoff_utc,
    rf.match_id;
