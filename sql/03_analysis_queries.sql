SET search_path TO bundesliga, public;

-- =========================================================
-- ANALYSIS 01: LONGEST UNBEATEN STREAK BY TEAM AND SEASON
-- =========================================================

WITH ordered_matches AS (
    SELECT
        league_shortcut,
        season_start_year,
        team_id,
        match_id,
        kickoff_utc,
        matchday,
        result,

        SUM(
            CASE WHEN result = 'LOSS' THEN 1 ELSE 0 END
        ) OVER (
            PARTITION BY
                league_shortcut,
                season_start_year,
                team_id
            ORDER BY
                kickoff_utc,
                matchday NULLS LAST,
                match_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS loss_group

    FROM fact_team_match

    WHERE result IN ('WIN', 'DRAW', 'LOSS')
      AND kickoff_utc IS NOT NULL
),

streaks AS (
    SELECT
        league_shortcut,
        season_start_year,
        team_id,
        loss_group,

        COUNT(*) AS unbeaten_matches,

        COUNT(*) FILTER (
            WHERE result = 'WIN'
        ) AS wins,

        COUNT(*) FILTER (
            WHERE result = 'DRAW'
        ) AS draws,

        MIN(kickoff_utc) AS streak_start,
        MAX(kickoff_utc) AS streak_end,

        (ARRAY_AGG(
            match_id ORDER BY kickoff_utc, matchday NULLS LAST, match_id
        ))[1] AS first_match_id,

        (ARRAY_AGG(
            match_id ORDER BY kickoff_utc DESC, matchday DESC NULLS FIRST, match_id DESC
        ))[1] AS last_match_id

    FROM ordered_matches

    WHERE result IN ('WIN', 'DRAW')

    GROUP BY
        league_shortcut,
        season_start_year,
        team_id,
        loss_group
),

ranked_streaks AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY
                league_shortcut,
                season_start_year,
                team_id
            ORDER BY
                unbeaten_matches DESC,
                streak_start ASC
        ) AS streak_rank

    FROM streaks
)

SELECT
    rs.league_shortcut,
    rs.season_start_year,
    t.team_name,

    rs.unbeaten_matches,
    rs.wins,
    rs.draws,

    rs.streak_start,
    rs.streak_end,

    rs.first_match_id,
    rs.last_match_id

FROM ranked_streaks rs

JOIN dim_team t
    ON t.team_id = rs.team_id

WHERE rs.streak_rank = 1

ORDER BY
    rs.league_shortcut,
    rs.season_start_year,
    rs.unbeaten_matches DESC,
    t.team_name;

-- =========================================================
-- ANALYSIS 02: ROLLING FIVE-MATCH TEAM FORM
-- =========================================================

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

        COUNT(*) FILTER (
            WHERE result = 'WIN'
        ) OVER five_matches AS wins,

        COUNT(*) FILTER (
            WHERE result = 'DRAW'
        ) OVER five_matches AS draws,

        COUNT(*) FILTER (
            WHERE result = 'LOSS'
        ) OVER five_matches AS losses,

        SUM(points) OVER five_matches AS rolling_points

    FROM team_matches

    WINDOW five_matches AS (
        PARTITION BY
            league_shortcut,
            season_start_year,
            team_id

        ORDER BY
            kickoff_utc,
            matchday NULLS LAST,
            match_id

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


-- =========================================================
-- =========================================================
-- ANALYSIS 03: PROMOTION POINTS VS FINAL BL2 ELO
-- =========================================================

WITH canonical_matches AS (
    SELECT
        fm.league_shortcut,
        fm.season_start_year,
        fm.match_id,
        fm.kickoff_utc,
        fm.matchday,
        fm.team_id AS source_team_id,

        CASE
            WHEN fm.team_id = 123 THEN 175
            WHEN fm.team_id = 4437 THEN 398
            WHEN fm.team_id = 1067 THEN 66
            ELSE fm.team_id
        END AS canonical_team_id,

        fm.result,
        fm.goals_scored,
        fm.goals_conceded

    FROM bundesliga.fact_team_match fm

    WHERE fm.result IN ('WIN', 'DRAW', 'LOSS')
      AND fm.kickoff_utc IS NOT NULL
),

bl2_performance AS (
    SELECT
        season_start_year,
        canonical_team_id,

        COUNT(*) AS matches_played,

        COUNT(*) FILTER (
            WHERE result = 'WIN'
        ) AS wins,

        COUNT(*) FILTER (
            WHERE result = 'DRAW'
        ) AS draws,

        COUNT(*) FILTER (
            WHERE result = 'LOSS'
        ) AS losses,

        SUM(
            CASE
                WHEN result = 'WIN' THEN 3
                WHEN result = 'DRAW' THEN 1
                ELSE 0
            END
        ) AS promotion_season_points,

        SUM(goals_scored) AS goals_scored,
        SUM(goals_conceded) AS goals_conceded,
        SUM(goals_scored - goals_conceded) AS goal_difference

    FROM canonical_matches

    WHERE league_shortcut = 'bl2'

    GROUP BY
        season_start_year,
        canonical_team_id
),

bl1_appearances AS (
    SELECT DISTINCT
        season_start_year,
        canonical_team_id

    FROM canonical_matches

    WHERE league_shortcut = 'bl1'
),

promoted_teams AS (
    SELECT
        p.*

    FROM bl2_performance p

    JOIN bl1_appearances b
        ON b.canonical_team_id = p.canonical_team_id
       AND b.season_start_year = p.season_start_year + 1

    WHERE p.season_start_year BETWEEN 2010 AND 2024
),

last_bl2_match AS (
    SELECT DISTINCT ON (
        c.season_start_year,
        c.canonical_team_id
    )
        c.season_start_year,
        c.canonical_team_id,
        c.source_team_id,
        c.match_id,
        c.kickoff_utc

    FROM canonical_matches c

    JOIN promoted_teams p
        ON p.season_start_year = c.season_start_year
       AND p.canonical_team_id = c.canonical_team_id

    WHERE c.league_shortcut = 'bl2'

    ORDER BY
        c.season_start_year,
        c.canonical_team_id,
        c.kickoff_utc DESC,
        c.match_id DESC
),

final_elo AS (
    SELECT
        lm.season_start_year,
        lm.canonical_team_id,
        lm.match_id AS final_bl2_match_id,
        lm.kickoff_utc AS final_bl2_match_kickoff,
        er.rating_after AS final_bl2_elo

    FROM last_bl2_match lm

    JOIN bundesliga.elo_rating er
        ON er.match_id = lm.match_id
       AND er.team_id = lm.source_team_id
),

combined AS (
    SELECT
        p.*,
        fe.final_bl2_match_id,
        fe.final_bl2_match_kickoff,
        fe.final_bl2_elo

    FROM promoted_teams p

    LEFT JOIN final_elo fe
        ON fe.season_start_year = p.season_start_year
       AND fe.canonical_team_id = p.canonical_team_id
),

ranked AS (
    SELECT
        *,

        RANK() OVER (
            PARTITION BY season_start_year
            ORDER BY
                promotion_season_points DESC,
                goal_difference DESC,
                goals_scored DESC
        ) AS bl2_points_rank,

        RANK() OVER (
            PARTITION BY season_start_year
            ORDER BY final_bl2_elo DESC NULLS LAST
        ) AS final_elo_rank

    FROM combined
)

SELECT
    r.season_start_year AS bl2_season,
    r.season_start_year + 1 AS bl1_season,

    t.team_name,

    r.matches_played,
    r.wins,
    r.draws,
    r.losses,

    r.promotion_season_points,
    r.goals_scored,
    r.goals_conceded,
    r.goal_difference,

    r.bl2_points_rank,

    ROUND(r.final_bl2_elo::NUMERIC, 2) AS final_bl2_elo,
    r.final_elo_rank,

    ROUND(
        (
            CORR(
                r.promotion_season_points::DOUBLE PRECISION,
                r.final_bl2_elo::DOUBLE PRECISION
            ) OVER ()
        )::NUMERIC,
        4
    ) AS overall_pearson_correlation,

    r.final_bl2_match_id,
    r.final_bl2_match_kickoff

FROM ranked r

JOIN bundesliga.dim_team t
    ON t.team_id = r.canonical_team_id

ORDER BY
    r.season_start_year,
    r.promotion_season_points DESC,
    t.team_name;
