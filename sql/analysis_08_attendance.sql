-- ANALYSIS 08: ATTENDANCE AND HOME ADVANTAGE
-- All calculations are read-only. No source records are modified.

\echo '========== 1. ATTENDANCE COVERAGE =========='

SELECT
    COUNT(*) AS total_matches,
    COUNT(attendance) AS attendance_available,
    COUNT(*) FILTER (WHERE attendance IS NULL) AS attendance_missing,
    ROUND(
        100.0 * COUNT(attendance) / NULLIF(COUNT(*), 0), 2
    ) AS attendance_coverage_pct,
    COUNT(*) FILTER (WHERE attendance = 0) AS zero_attendance,
    COUNT(*) FILTER (WHERE attendance = 450000) AS flagged_450k
FROM bundesliga.fact_match;

\echo '========== 2. MATCH-LEVEL CORRELATION =========='

WITH base AS (
    SELECT
        fm.match_id,
        fm.attendance::double precision AS attendance,
        CASE ftm.result
            WHEN 'WIN' THEN 3
            WHEN 'DRAW' THEN 1
            WHEN 'LOSS' THEN 0
        END::double precision AS home_points
    FROM bundesliga.fact_match fm
    JOIN bundesliga.fact_team_match ftm
      ON fm.match_id = ftm.match_id
     AND ftm.match_role = 'HOME'
    WHERE fm.attendance > 0
      AND fm.attendance <> 450000
),
ranked AS (
    SELECT *,
        (
            RANK() OVER (ORDER BY attendance)::numeric
            + (COUNT(*) OVER (PARTITION BY attendance) - 1) / 2.0
        )::double precision AS attendance_midrank,
        (
            RANK() OVER (ORDER BY home_points)::numeric
            + (COUNT(*) OVER (PARTITION BY home_points) - 1) / 2.0
        )::double precision AS points_midrank
    FROM base
)
SELECT
    COUNT(*) AS matches,
    ROUND(AVG(attendance)::numeric, 2) AS average_attendance,
    ROUND(AVG(home_points)::numeric, 4) AS average_home_points,
    ROUND(CORR(attendance, home_points)::numeric, 6) AS pearson,
    ROUND(CORR(attendance_midrank, points_midrank)::numeric, 6) AS spearman
FROM ranked;

\echo '========== 3. ZERO-INCLUSIVE SENSITIVITY =========='

WITH base AS (
    SELECT
        fm.attendance::double precision AS attendance,
        CASE ftm.result
            WHEN 'WIN' THEN 3
            WHEN 'DRAW' THEN 1
            WHEN 'LOSS' THEN 0
        END::double precision AS home_points
    FROM bundesliga.fact_match fm
    JOIN bundesliga.fact_team_match ftm
      ON fm.match_id = ftm.match_id
     AND ftm.match_role = 'HOME'
    WHERE fm.attendance IS NOT NULL
      AND fm.attendance <> 450000
)
SELECT
    COUNT(*) AS matches,
    COUNT(*) FILTER (WHERE attendance = 0) AS zero_attendance,
    ROUND(CORR(attendance, home_points)::numeric, 6) AS pearson
FROM base;

\echo '========== 4. LEAGUE-SEASON ADJUSTED CORRELATION =========='

WITH base AS (
    SELECT
        fm.match_id,
        fm.league_shortcut,
        fm.season_start_year,
        fm.attendance::double precision AS attendance,
        CASE ftm.result
            WHEN 'WIN' THEN 3
            WHEN 'DRAW' THEN 1
            WHEN 'LOSS' THEN 0
        END::double precision AS home_points
    FROM bundesliga.fact_match fm
    JOIN bundesliga.fact_team_match ftm
      ON fm.match_id = ftm.match_id
     AND ftm.match_role = 'HOME'
    WHERE fm.attendance > 0
      AND fm.attendance <> 450000
),
centered AS (
    SELECT *,
        attendance - AVG(attendance) OVER (
            PARTITION BY league_shortcut, season_start_year
        ) AS attendance_deviation,
        home_points - AVG(home_points) OVER (
            PARTITION BY league_shortcut, season_start_year
        ) AS points_deviation
    FROM base
)
SELECT
    COUNT(*) AS matches,
    COUNT(DISTINCT (league_shortcut, season_start_year)) AS league_seasons,
    ROUND(
        CORR(attendance_deviation, points_deviation)::numeric, 6
    ) AS adjusted_correlation
FROM centered;

\echo '========== 5. MINIMUM 30 MATCH ROBUSTNESS =========='

WITH base AS (
    SELECT
        fm.match_id,
        fm.league_shortcut,
        fm.season_start_year,
        fm.attendance::double precision AS attendance,
        CASE ftm.result
            WHEN 'WIN' THEN 3
            WHEN 'DRAW' THEN 1
            WHEN 'LOSS' THEN 0
        END::double precision AS home_points
    FROM bundesliga.fact_match fm
    JOIN bundesliga.fact_team_match ftm
      ON fm.match_id = ftm.match_id
     AND ftm.match_role = 'HOME'
    WHERE fm.attendance > 0
      AND fm.attendance <> 450000
),
eligible AS (
    SELECT league_shortcut, season_start_year
    FROM base
    GROUP BY league_shortcut, season_start_year
    HAVING COUNT(*) >= 30
),
centered AS (
    SELECT b.*,
        b.attendance - AVG(b.attendance) OVER (
            PARTITION BY b.league_shortcut, b.season_start_year
        ) AS attendance_deviation,
        b.home_points - AVG(b.home_points) OVER (
            PARTITION BY b.league_shortcut, b.season_start_year
        ) AS points_deviation
    FROM base b
    JOIN eligible e USING (league_shortcut, season_start_year)
)
SELECT
    COUNT(*) AS matches,
    COUNT(DISTINCT (league_shortcut, season_start_year)) AS eligible_league_seasons,
    ROUND(
        CORR(attendance_deviation, points_deviation)::numeric, 6
    ) AS adjusted_correlation
FROM centered;

\echo '========== 6. SEASON-WISE CORRELATION =========='

SELECT
    fm.league_shortcut,
    fm.season_start_year,
    COUNT(*) AS matches,
    ROUND(AVG(fm.attendance)::numeric, 0) AS average_attendance,
    ROUND(
        CORR(
            fm.attendance::double precision,
            CASE ftm.result
                WHEN 'WIN' THEN 3.0
                WHEN 'DRAW' THEN 1.0
                WHEN 'LOSS' THEN 0.0
            END
        )::numeric, 4
    ) AS pearson_correlation
FROM bundesliga.fact_match fm
JOIN bundesliga.fact_team_match ftm
  ON fm.match_id = ftm.match_id
 AND ftm.match_role = 'HOME'
WHERE fm.attendance > 0
  AND fm.attendance <> 450000
GROUP BY fm.league_shortcut, fm.season_start_year
ORDER BY fm.league_shortcut, fm.season_start_year;

\echo '========== 7. VERIFIED STADIUM ATTENDANCE =========='

SELECT
    v.canonical_stadium,
    COUNT(*) AS total_matches,
    COUNT(*) FILTER (WHERE fm.attendance IS NOT NULL) AS attendance_reported,
    COUNT(*) FILTER (WHERE fm.attendance = 0) AS zero_attendance,
    COUNT(*) FILTER (WHERE fm.attendance = 450000) AS flagged_450k,
    COUNT(*) FILTER (
        WHERE fm.attendance > 0 AND fm.attendance <> 450000
    ) AS usable_attendance,
    ROUND(
        AVG(fm.attendance) FILTER (
            WHERE fm.attendance > 0 AND fm.attendance <> 450000
        )::numeric, 2
    ) AS average_attendance
FROM bundesliga.fact_match fm
JOIN bundesliga.dim_venue v
  ON fm.venue_id = v.venue_id
WHERE v.mapping_status = 'MANUALLY_MAPPED'
  AND v.canonical_stadium IS NOT NULL
GROUP BY v.canonical_stadium
ORDER BY average_attendance DESC NULLS LAST;

\echo '========== 8. FLAGGED SOURCE ATTENDANCE =========='

SELECT
    match_id,
    league_shortcut,
    season_start_year,
    attendance,
    venue_id
FROM bundesliga.fact_match
WHERE attendance = 450000
   OR attendance < 0
ORDER BY attendance DESC, match_id;
