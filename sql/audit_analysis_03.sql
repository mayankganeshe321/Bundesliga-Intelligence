WITH results AS (
    SELECT
        COUNT(*) AS total_observations,
        COUNT(DISTINCT (bl2_season, canonical_team_id)) AS unique_promotions,
        COUNT(*) FILTER (WHERE pre_promotion_elo IS NULL) AS missing_elo,
        COUNT(*) FILTER (WHERE first_bl1_points IS NULL) AS missing_points,
        COUNT(*) FILTER (WHERE matches_played <> 34) AS invalid_match_counts,
        COUNT(DISTINCT canonical_team_id) AS unique_teams
    FROM (
        -- Analysis query ka output audit karne ke liye
        SELECT
            bl2_season,
            canonical_team_id,
            pre_promotion_elo,
            first_bl1_points,
            matches_played
        FROM (
            SELECT
                p.bl2_season,
                p.canonical_team_id,
                elo.pre_promotion_elo,
                bp.first_bl1_points,
                bp.matches_played
            FROM (
                SELECT DISTINCT
                    bl2.season_start_year AS bl2_season,
                    bl2.team_id AS canonical_team_id
                FROM bundesliga.fact_team_match bl2
                JOIN bundesliga.fact_team_match bl1
                  ON bl1.team_id = bl2.team_id
                 AND bl1.league_shortcut = 'bl1'
                 AND bl1.season_start_year = bl2.season_start_year + 1
                WHERE bl2.league_shortcut = 'bl2'
                  AND bl2.season_start_year BETWEEN 2010 AND 2024
            ) p
            LEFT JOIN LATERAL (
                SELECT er.rating_after AS pre_promotion_elo
                FROM bundesliga.fact_team_match ftm
                JOIN bundesliga.elo_rating er
                  ON er.match_id = ftm.match_id
                 AND er.team_id = ftm.team_id
                WHERE ftm.league_shortcut = 'bl2'
                  AND ftm.season_start_year = p.bl2_season
                  AND ftm.team_id = p.canonical_team_id
                ORDER BY ftm.kickoff_utc DESC, ftm.match_id DESC
                LIMIT 1
            ) elo ON TRUE
            LEFT JOIN LATERAL (
                SELECT
                    COUNT(*) AS matches_played,
                    SUM(CASE WHEN ftm.result = 'WIN' THEN 3
                             WHEN ftm.result = 'DRAW' THEN 1
                             ELSE 0 END) AS first_bl1_points
                FROM bundesliga.fact_team_match ftm
                WHERE ftm.league_shortcut = 'bl1'
                  AND ftm.season_start_year = p.bl2_season + 1
                  AND ftm.team_id = p.canonical_team_id
            ) bp ON TRUE
        ) audit_rows
    ) final_rows
)
SELECT * FROM results;
