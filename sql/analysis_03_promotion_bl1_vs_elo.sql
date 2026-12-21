-- =========================================================
-- ANALYSIS 03: FIRST BL1 SEASON POINTS VS PRE-PROMOTION ELO
-- =========================================================

WITH canonical_matches AS (
    SELECT
        fm.league_shortcut,
        fm.season_start_year,
        fm.match_id,
        fm.kickoff_utc,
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

promoted_teams AS (
    SELECT DISTINCT
        bl2.season_start_year AS bl2_season,
        bl2.canonical_team_id
    FROM canonical_matches bl2
    JOIN canonical_matches bl1
      ON bl1.canonical_team_id = bl2.canonical_team_id
     AND bl1.league_shortcut = 'bl1'
     AND bl1.season_start_year = bl2.season_start_year + 1
    WHERE bl2.league_shortcut = 'bl2'
      AND bl2.season_start_year BETWEEN 2010 AND 2024
),

last_bl2_match AS (
    SELECT DISTINCT ON (
        p.bl2_season,
        p.canonical_team_id
    )
        p.bl2_season,
        p.canonical_team_id,
        fm.match_id,
        fm.source_team_id,
        fm.kickoff_utc
    FROM promoted_teams p
    JOIN canonical_matches fm
      ON fm.league_shortcut = 'bl2'
     AND fm.season_start_year = p.bl2_season
     AND fm.canonical_team_id = p.canonical_team_id
    ORDER BY
        p.bl2_season,
        p.canonical_team_id,
        fm.kickoff_utc DESC,
        fm.match_id DESC
),

pre_promotion_elo AS (
    SELECT
        lb.bl2_season,
        lb.canonical_team_id,
        lb.match_id AS final_bl2_match_id,
        lb.kickoff_utc AS final_bl2_match_kickoff,
        er.rating_after AS pre_promotion_elo
    FROM last_bl2_match lb
    JOIN bundesliga.elo_rating er
      ON er.match_id = lb.match_id
     AND er.team_id = lb.source_team_id
),

first_bl1_performance AS (
    SELECT
        cm.season_start_year AS bl1_season,
        cm.canonical_team_id,
        COUNT(*) AS matches_played,
        COUNT(*) FILTER (WHERE cm.result = 'WIN') AS wins,
        COUNT(*) FILTER (WHERE cm.result = 'DRAW') AS draws,
        COUNT(*) FILTER (WHERE cm.result = 'LOSS') AS losses,
        SUM(
            CASE
                WHEN cm.result = 'WIN' THEN 3
                WHEN cm.result = 'DRAW' THEN 1
                ELSE 0
            END
        ) AS first_bl1_points,
        SUM(cm.goals_scored) AS goals_scored,
        SUM(cm.goals_conceded) AS goals_conceded
    FROM canonical_matches cm
    WHERE cm.league_shortcut = 'bl1'
    GROUP BY
        cm.season_start_year,
        cm.canonical_team_id
),

analysis AS (
    SELECT
        p.bl2_season,
        p.bl2_season + 1 AS bl1_season,
        p.canonical_team_id,
        bp.matches_played,
        bp.wins,
        bp.draws,
        bp.losses,
        bp.first_bl1_points,
        bp.goals_scored,
        bp.goals_conceded,
        elo.pre_promotion_elo,
        elo.final_bl2_match_id,
        elo.final_bl2_match_kickoff
    FROM promoted_teams p
    JOIN first_bl1_performance bp
      ON bp.bl1_season = p.bl2_season + 1
     AND bp.canonical_team_id = p.canonical_team_id
    JOIN pre_promotion_elo elo
      ON elo.bl2_season = p.bl2_season
     AND elo.canonical_team_id = p.canonical_team_id
),

ranked AS (
    SELECT
        *,
        RANK() OVER (ORDER BY first_bl1_points)
            + (COUNT(*) OVER (PARTITION BY first_bl1_points) - 1) / 2.0
            AS points_rank,

        RANK() OVER (ORDER BY pre_promotion_elo)
            + (COUNT(*) OVER (PARTITION BY pre_promotion_elo) - 1) / 2.0
            AS elo_rank
    FROM analysis
),

statistics AS (
    SELECT
        CORR(
            first_bl1_points::DOUBLE PRECISION,
            pre_promotion_elo::DOUBLE PRECISION
        ) AS pearson_correlation,

        CORR(
            points_rank::DOUBLE PRECISION,
            elo_rank::DOUBLE PRECISION
        ) AS spearman_correlation
    FROM ranked
)

SELECT
    r.bl2_season,
    r.bl1_season,
    t.team_name,
    r.matches_played,
    r.wins,
    r.draws,
    r.losses,
    r.first_bl1_points,
    r.goals_scored,
    r.goals_conceded,
    ROUND(r.pre_promotion_elo::NUMERIC, 2) AS pre_promotion_elo,
    ROUND(s.pearson_correlation::NUMERIC, 4) AS pearson_correlation,
    ROUND(s.spearman_correlation::NUMERIC, 4) AS spearman_correlation,
    r.final_bl2_match_id,
    r.final_bl2_match_kickoff

FROM ranked r
JOIN bundesliga.dim_team t
  ON t.team_id = r.canonical_team_id
CROSS JOIN statistics s

ORDER BY
    r.bl2_season,
    r.first_bl1_points DESC,
    t.team_name;
