CREATE TEMP TABLE audit_coverage (
    total_matches BIGINT,
    attendance_available BIGINT,
    attendance_missing BIGINT,
    attendance_coverage_pct NUMERIC,
    zero_attendance BIGINT,
    flagged_450k BIGINT
);
\copy audit_coverage FROM 'reports/analysis_08/attendance_coverage.csv' CSV HEADER;

CREATE TEMP TABLE audit_match_correlation (
    matches BIGINT,
    average_attendance NUMERIC,
    average_home_points NUMERIC,
    pearson NUMERIC,
    spearman NUMERIC
);
\copy audit_match_correlation FROM 'reports/analysis_08/attendance_match_correlation.csv' CSV HEADER;

CREATE TEMP TABLE audit_zero_sensitivity (
    matches BIGINT,
    zero_attendance BIGINT,
    average_attendance NUMERIC,
    pearson NUMERIC
);
\copy audit_zero_sensitivity FROM 'reports/analysis_08/attendance_zero_sensitivity.csv' CSV HEADER;

CREATE TEMP TABLE audit_adjusted (
    matches BIGINT,
    league_seasons BIGINT,
    adjusted_correlation NUMERIC
);
\copy audit_adjusted FROM 'reports/analysis_08/attendance_adjusted_correlation.csv' CSV HEADER;

CREATE TEMP TABLE audit_season (
    league_shortcut TEXT,
    season_start_year INTEGER,
    matches BIGINT,
    average_attendance NUMERIC,
    pearson_correlation NUMERIC
);
\copy audit_season FROM 'reports/analysis_08/attendance_season_correlation.csv' CSV HEADER;

CREATE TEMP TABLE audit_stadium (
    canonical_stadium TEXT,
    total_matches BIGINT,
    attendance_reported BIGINT,
    zero_attendance BIGINT,
    flagged_450k BIGINT,
    usable_attendance BIGINT,
    average_attendance NUMERIC
);
\copy audit_stadium FROM 'reports/analysis_08/stadium_attendance.csv' CSV HEADER;

CREATE TEMP TABLE audit_anomalies (
    match_id BIGINT,
    league_shortcut TEXT,
    season_start_year INTEGER,
    attendance INTEGER,
    venue_id INTEGER
);
\copy audit_anomalies FROM 'reports/analysis_08/attendance_source_anomalies.csv' CSV HEADER;

\echo '========== ANALYSIS 08 EXPORT AUDIT =========='

WITH expected AS (
    SELECT
        COUNT(*)::bigint AS total_matches,
        COUNT(attendance)::bigint AS attendance_available,
        COUNT(*) FILTER (WHERE attendance IS NULL)::bigint AS attendance_missing,
        ROUND(100.0 * COUNT(attendance) / NULLIF(COUNT(*),0),2) AS attendance_coverage_pct,
        COUNT(*) FILTER (WHERE attendance=0)::bigint AS zero_attendance,
        COUNT(*) FILTER (WHERE attendance=450000)::bigint AS flagged_450k
    FROM bundesliga.fact_match
),
differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM audit_coverage)
    UNION ALL
    (SELECT * FROM audit_coverage EXCEPT ALL SELECT * FROM expected)
)
SELECT 'coverage' AS audit, COUNT(*) AS mismatches,
       CASE WHEN COUNT(*)=0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM differences;

WITH base AS (
    SELECT
        fm.attendance::double precision AS attendance,
        CASE ftm.result WHEN 'WIN' THEN 3.0 WHEN 'DRAW' THEN 1.0 WHEN 'LOSS' THEN 0.0 END AS home_points
    FROM bundesliga.fact_match fm
    JOIN bundesliga.fact_team_match ftm
      ON fm.match_id=ftm.match_id AND ftm.match_role='HOME'
    WHERE fm.attendance>0 AND fm.attendance<>450000
),
ranked AS (
    SELECT *,
        (RANK() OVER (ORDER BY attendance)::numeric+
         (COUNT(*) OVER (PARTITION BY attendance)-1)/2.0)::double precision AS attendance_midrank,
        (RANK() OVER (ORDER BY home_points)::numeric+
         (COUNT(*) OVER (PARTITION BY home_points)-1)/2.0)::double precision AS points_midrank
    FROM base
),
expected AS (
    SELECT COUNT(*)::bigint AS matches,
        ROUND(AVG(attendance)::numeric,2) AS average_attendance,
        ROUND(AVG(home_points)::numeric,4) AS average_home_points,
        ROUND(CORR(attendance,home_points)::numeric,6) AS pearson,
        ROUND(CORR(attendance_midrank,points_midrank)::numeric,6) AS spearman
    FROM ranked
),
differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM audit_match_correlation)
    UNION ALL
    (SELECT * FROM audit_match_correlation EXCEPT ALL SELECT * FROM expected)
)
SELECT 'match_correlation' AS audit, COUNT(*) AS mismatches,
       CASE WHEN COUNT(*)=0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM differences;

WITH base AS (
    SELECT fm.attendance::double precision AS attendance,
        CASE ftm.result WHEN 'WIN' THEN 3.0 WHEN 'DRAW' THEN 1.0 WHEN 'LOSS' THEN 0.0 END AS home_points
    FROM bundesliga.fact_match fm
    JOIN bundesliga.fact_team_match ftm
      ON fm.match_id=ftm.match_id AND ftm.match_role='HOME'
    WHERE fm.attendance IS NOT NULL AND fm.attendance<>450000
),
expected AS (
    SELECT COUNT(*)::bigint AS matches,
        COUNT(*) FILTER (WHERE attendance=0)::bigint AS zero_attendance,
        ROUND(AVG(attendance)::numeric,2) AS average_attendance,
        ROUND(CORR(attendance,home_points)::numeric,6) AS pearson
    FROM base
),
differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM audit_zero_sensitivity)
    UNION ALL
    (SELECT * FROM audit_zero_sensitivity EXCEPT ALL SELECT * FROM expected)
)
SELECT 'zero_sensitivity' AS audit, COUNT(*) AS mismatches,
       CASE WHEN COUNT(*)=0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM differences;

WITH base AS (
    SELECT fm.league_shortcut, fm.season_start_year,
        fm.attendance::double precision AS attendance,
        CASE ftm.result WHEN 'WIN' THEN 3.0 WHEN 'DRAW' THEN 1.0 WHEN 'LOSS' THEN 0.0 END AS home_points
    FROM bundesliga.fact_match fm
    JOIN bundesliga.fact_team_match ftm
      ON fm.match_id=ftm.match_id AND ftm.match_role='HOME'
    WHERE fm.attendance>0 AND fm.attendance<>450000
),
centered AS (
    SELECT *,
        attendance-AVG(attendance) OVER (PARTITION BY league_shortcut,season_start_year) AS attendance_deviation,
        home_points-AVG(home_points) OVER (PARTITION BY league_shortcut,season_start_year) AS points_deviation
    FROM base
),
expected AS (
    SELECT COUNT(*)::bigint AS matches,
        COUNT(DISTINCT (league_shortcut,season_start_year))::bigint AS league_seasons,
        ROUND(CORR(attendance_deviation,points_deviation)::numeric,6) AS adjusted_correlation
    FROM centered
),
differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM audit_adjusted)
    UNION ALL
    (SELECT * FROM audit_adjusted EXCEPT ALL SELECT * FROM expected)
)
SELECT 'adjusted_correlation' AS audit, COUNT(*) AS mismatches,
       CASE WHEN COUNT(*)=0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM differences;

WITH expected AS (
    SELECT fm.league_shortcut, fm.season_start_year,
        COUNT(*)::bigint AS matches,
        ROUND(AVG(fm.attendance)::numeric,0) AS average_attendance,
        ROUND(CORR(fm.attendance::double precision,
            CASE ftm.result WHEN 'WIN' THEN 3.0 WHEN 'DRAW' THEN 1.0 WHEN 'LOSS' THEN 0.0 END
        )::numeric,4) AS pearson_correlation
    FROM bundesliga.fact_match fm
    JOIN bundesliga.fact_team_match ftm
      ON fm.match_id=ftm.match_id AND ftm.match_role='HOME'
    WHERE fm.attendance>0 AND fm.attendance<>450000
    GROUP BY fm.league_shortcut,fm.season_start_year
),
differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM audit_season)
    UNION ALL
    (SELECT * FROM audit_season EXCEPT ALL SELECT * FROM expected)
)
SELECT 'season_correlation' AS audit, COUNT(*) AS mismatches,
       CASE WHEN COUNT(*)=0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM differences;

WITH expected AS (
    SELECT v.canonical_stadium,
        COUNT(*)::bigint AS total_matches,
        COUNT(*) FILTER (WHERE fm.attendance IS NOT NULL)::bigint AS attendance_reported,
        COUNT(*) FILTER (WHERE fm.attendance=0)::bigint AS zero_attendance,
        COUNT(*) FILTER (WHERE fm.attendance=450000)::bigint AS flagged_450k,
        COUNT(*) FILTER (WHERE fm.attendance>0 AND fm.attendance<>450000)::bigint AS usable_attendance,
        ROUND(AVG(fm.attendance) FILTER (
            WHERE fm.attendance>0 AND fm.attendance<>450000
        )::numeric,2) AS average_attendance
    FROM bundesliga.fact_match fm
    JOIN bundesliga.dim_venue v ON fm.venue_id=v.venue_id
    WHERE v.mapping_status='MANUALLY_MAPPED'
      AND v.canonical_stadium IS NOT NULL
    GROUP BY v.canonical_stadium
),
differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM audit_stadium)
    UNION ALL
    (SELECT * FROM audit_stadium EXCEPT ALL SELECT * FROM expected)
)
SELECT 'stadium_attendance' AS audit, COUNT(*) AS mismatches,
       CASE WHEN COUNT(*)=0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM differences;

WITH expected AS (
    SELECT match_id, league_shortcut, season_start_year, attendance, venue_id
    FROM bundesliga.fact_match
    WHERE attendance=450000 OR attendance<0
),
differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM audit_anomalies)
    UNION ALL
    (SELECT * FROM audit_anomalies EXCEPT ALL SELECT * FROM expected)
)
SELECT 'source_anomalies' AS audit, COUNT(*) AS mismatches,
       CASE WHEN COUNT(*)=0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM differences;

\echo '========== EXPORT ROW COUNTS =========='
SELECT 'coverage' AS export, COUNT(*) AS rows FROM audit_coverage
UNION ALL SELECT 'match_correlation', COUNT(*) FROM audit_match_correlation
UNION ALL SELECT 'zero_sensitivity', COUNT(*) FROM audit_zero_sensitivity
UNION ALL SELECT 'adjusted_correlation', COUNT(*) FROM audit_adjusted
UNION ALL SELECT 'season_correlation', COUNT(*) FROM audit_season
UNION ALL SELECT 'stadium_attendance', COUNT(*) FROM audit_stadium
UNION ALL SELECT 'source_anomalies', COUNT(*) FROM audit_anomalies
ORDER BY export;
