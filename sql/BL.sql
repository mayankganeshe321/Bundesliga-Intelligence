-- SET search_path TO bundesliga, public;

-- -- 1. Actual row counts
-- SELECT 'dim_league' AS table_name, COUNT(*) AS total_rows FROM dim_league
-- UNION ALL
-- SELECT 'dim_team', COUNT(*) FROM dim_team
-- UNION ALL
-- SELECT 'dim_venue', COUNT(*) FROM dim_venue
-- UNION ALL
-- SELECT 'fact_match', COUNT(*) FROM fact_match
-- UNION ALL
-- SELECT 'fact_goal', COUNT(*) FROM fact_goal;

-- -- 2. League distribution
-- SELECT league_shortcut, COUNT(*) AS total_matches
-- FROM fact_match
-- GROUP BY league_shortcut
-- ORDER BY league_shortcut;

-- -- 3. Match completion
-- SELECT is_finished, COUNT(*) AS total_matches
-- FROM fact_match
-- GROUP BY is_finished
-- ORDER BY is_finished;

-- -- 4. ETL execution log
-- SELECT *
-- FROM etl_run_log
-- ORDER BY run_id DESC;

-- -- 5. Analytical view verification
-- SELECT
--     COUNT(*) AS total_team_match_records,
--     COUNT(DISTINCT match_id) AS unique_matches
-- FROM fact_team_match;

-- SET search_path TO bundesliga, public;

-- SELECT
--     'MATCHES' AS data_area,
--     COUNT(*) AS total_records,
--     COUNT(*) FILTER (WHERE venue_id IS NULL) AS missing_venue,
--     COUNT(*) FILTER (WHERE attendance IS NULL) AS missing_attendance,
--     COUNT(*) FILTER (
--         WHERE home_goals_ft IS NULL OR away_goals_ft IS NULL
--     ) AS missing_full_time_score
-- FROM fact_match

-- UNION ALL

-- SELECT
--     'GOAL EVENTS',
--     COUNT(*),
--     COUNT(*) FILTER (WHERE scoring_team_id IS NULL),
--     COUNT(*) FILTER (WHERE goal_getter_name IS NULL),
--     COUNT(*) FILTER (WHERE match_minute IS NULL)
-- FROM fact_goal;

-- SET search_path TO bundesliga, public;

-- SELECT
--     league_shortcut,
--     COUNT(*) AS total_goal_events,

--     COUNT(*) FILTER (
--         WHERE scoring_team_id IS NULL
--     ) AS missing_scoring_team,

--     COUNT(*) FILTER (
--         WHERE goal_getter_name IS NULL
--     ) AS missing_scorer,

--     COUNT(*) FILTER (
--         WHERE match_minute IS NULL
--     ) AS missing_minute,

--     COUNT(*) FILTER (
--         WHERE scoring_team_id IS NULL
--            OR goal_getter_name IS NULL
--            OR match_minute IS NULL
--     ) AS events_with_incomplete_metadata

-- FROM fact_goal
-- GROUP BY league_shortcut
-- ORDER BY league_shortcut;


-- BEGIN;

-- SET search_path TO bundesliga, public;

-- -- Remove previous records from this validation batch
-- DELETE FROM dq_results
-- WHERE check_name LIKE 'POST_LOAD_%';

-- WITH checks AS (

--     SELECT
--         'POST_LOAD_MISSING_VENUE' AS check_name,
--         'fact_match' AS table_name,
--         'WARNING' AS severity,
--         COUNT(*) AS issue_count,
--         jsonb_build_object(
--             'description', 'Matches with missing venue information'
--         ) AS details
--     FROM fact_match
--     WHERE venue_id IS NULL

--     UNION ALL

--     SELECT
--         'POST_LOAD_MISSING_ATTENDANCE',
--         'fact_match',
--         'WARNING',
--         COUNT(*),
--         jsonb_build_object(
--             'description', 'Matches with missing attendance'
--         )
--     FROM fact_match
--     WHERE attendance IS NULL

--     UNION ALL

--     SELECT
--         'POST_LOAD_MISSING_FT_SCORE',
--         'fact_match',
--         'INFO',
--         COUNT(*),
--         jsonb_build_object(
--             'description', 'Matches with incomplete full-time scores'
--         )
--     FROM fact_match
--     WHERE home_goals_ft IS NULL OR away_goals_ft IS NULL

--     UNION ALL

--     SELECT
--         'POST_LOAD_MISSING_SCORING_TEAM',
--         'fact_goal',
--         'WARNING',
--         COUNT(*),
--         jsonb_build_object(
--             'description', 'Goal events without scoring team'
--         )
--     FROM fact_goal
--     WHERE scoring_team_id IS NULL

--     UNION ALL

--     SELECT
--         'POST_LOAD_MISSING_SCORER',
--         'fact_goal',
--         'WARNING',
--         COUNT(*),
--         jsonb_build_object(
--             'description', 'Goal events without scorer name'
--         )
--     FROM fact_goal
--     WHERE goal_getter_name IS NULL

--     UNION ALL

--     SELECT
--         'POST_LOAD_MISSING_MINUTE',
--         'fact_goal',
--         'WARNING',
--         COUNT(*),
--         jsonb_build_object(
--             'description', 'Goal events without match minute'
--         )
--     FROM fact_goal
--     WHERE match_minute IS NULL

--     UNION ALL

--     SELECT
--         'POST_LOAD_INCOMPLETE_METADATA_' || LOWER(league_shortcut),
--         'fact_goal',
--         'WARNING',
--         COUNT(*),
--         jsonb_build_object(
--             'league', league_shortcut,
--             'description', 'Goal events with one or more missing metadata fields'
--         )
--     FROM fact_goal
--     WHERE scoring_team_id IS NULL
--        OR goal_getter_name IS NULL
--        OR match_minute IS NULL
--     GROUP BY league_shortcut
-- )

-- INSERT INTO dq_results (
--     check_name,
--     table_name,
--     severity,
--     issue_count,
--     details
-- )
-- SELECT
--     check_name,
--     table_name,
--     severity,
--     issue_count,
--     details
-- FROM checks;

-- COMMIT;



-- SELECT
--     check_name,
--     table_name,
--     severity,
--     issue_count,
--     details
-- FROM bundesliga.dq_results
-- ORDER BY check_name;



-- SET search_path TO bundesliga, public;

-- -- 1. Duplicate primary keys
-- SELECT 'dim_team' AS table_name,
--        COUNT(*) - COUNT(DISTINCT team_id) AS duplicate_keys
-- FROM dim_team

-- UNION ALL

-- SELECT 'dim_venue',
--        COUNT(*) - COUNT(DISTINCT venue_id)
-- FROM dim_venue

-- UNION ALL

-- SELECT 'fact_match',
--        COUNT(*) - COUNT(DISTINCT match_id)
-- FROM fact_match

-- UNION ALL

-- SELECT 'fact_goal',
--        COUNT(*) - COUNT(DISTINCT goal_id)
-- FROM fact_goal;


-- -- 2. Match-to-goal relationship
-- SELECT
--     COUNT(DISTINCT g.match_id) AS matches_with_goal_events,
--     COUNT(*) AS total_goal_events,
--     COUNT(DISTINCT m.match_id) AS matched_parent_records
-- FROM fact_goal g
-- LEFT JOIN fact_match m
--     ON g.match_id = m.match_id;


-- -- 3. Team reference integrity
-- SELECT
--     COUNT(*) FILTER (WHERE t1.team_id IS NULL) AS missing_home_team,
--     COUNT(*) FILTER (WHERE t2.team_id IS NULL) AS missing_away_team
-- FROM fact_match m
-- LEFT JOIN dim_team t1 ON m.home_team_id = t1.team_id
-- LEFT JOIN dim_team t2 ON m.away_team_id = t2.team_id;


-- -- 4. Venue reference integrity
-- SELECT COUNT(*) AS invalid_venue_references
-- FROM fact_match m
-- LEFT JOIN dim_venue v ON m.venue_id = v.venue_id
-- WHERE m.venue_id IS NOT NULL
--   AND v.venue_id IS NULL;


-- SELECT
--     COUNT(DISTINCT g.match_id) AS matches_with_goal_events,
--     COUNT(*) AS total_goal_events,
--     COUNT(DISTINCT m.match_id) AS matched_parent_records
-- FROM bundesliga.fact_goal g
-- LEFT JOIN bundesliga.fact_match m
--     ON g.match_id = m.match_id;



-- SELECT
--     COUNT(*) AS matches_without_goal_events,

--     COUNT(*) FILTER (
--         WHERE home_goals_ft = 0
--           AND away_goals_ft = 0
--     ) AS genuine_zero_zero_matches,

--     COUNT(*) FILTER (
--         WHERE home_goals_ft + away_goals_ft > 0
--     ) AS matches_with_score_but_no_goal_events,

--     COUNT(*) FILTER (
--         WHERE home_goals_ft IS NULL
--            OR away_goals_ft IS NULL
--     ) AS matches_with_missing_score

-- FROM bundesliga.fact_match m

-- WHERE NOT EXISTS (
--     SELECT 1
--     FROM bundesliga.fact_goal g
--     WHERE g.match_id = m.match_id
-- );

-- SELECT
--     m.match_id,
--     m.league_shortcut,
--     m.season_start_year,
--     m.kickoff_utc,
--     ht.team_name AS home_team,
--     at.team_name AS away_team,
--     m.home_goals_ft,
--     m.away_goals_ft,
--     m.venue_id
-- FROM bundesliga.fact_match m
-- JOIN bundesliga.dim_team ht
--     ON ht.team_id = m.home_team_id
-- JOIN bundesliga.dim_team at
--     ON at.team_id = m.away_team_id
-- WHERE (m.home_goals_ft + m.away_goals_ft) > 0
-- AND NOT EXISTS (
--     SELECT 1
--     FROM bundesliga.fact_goal g
--     WHERE g.match_id = m.match_id
-- )
-- ORDER BY m.season_start_year, m.league_shortcut, m.kickoff_utc;



-- SELECT
--     column_name,
--     data_type,
--     is_nullable,
--     column_default
-- FROM information_schema.columns
-- WHERE table_schema = 'bundesliga'
--   AND table_name = 'elo_rating'
-- ORDER BY ordinal_position;


-- WITH latest_ratings AS (
--     SELECT DISTINCT ON (er.team_id)
--         er.team_id,
--         er.rating_after AS final_elo
--     FROM bundesliga.elo_rating er
--     JOIN bundesliga.fact_match fm
--         ON fm.match_id = er.match_id
--     ORDER BY
--         er.team_id,
--         fm.kickoff_utc DESC,
--         er.match_id DESC,
--         er.elo_id DESC
-- )
-- SELECT
--     RANK() OVER (ORDER BY lr.final_elo DESC) AS rank,
--     dt.team_id,
--     dt.team_name,
--     ROUND(lr.final_elo, 2) AS final_elo
-- FROM latest_ratings lr
-- JOIN bundesliga.dim_team dt
--     ON dt.team_id = lr.team_id
-- ORDER BY lr.final_elo DESC
-- LIMIT 10;


-- WITH match_audit AS (
--     SELECT
--         match_id,
--         COUNT(*) AS team_records,
--         SUM(rating_change) AS net_rating_change
--     FROM bundesliga.elo_rating
--     GROUP BY match_id
-- ),
-- record_audit AS (
--     SELECT
--         COUNT(*) AS total_records,
--         COUNT(DISTINCT match_id) AS total_matches,
--         COUNT(DISTINCT team_id) AS total_teams,
--         COUNT(*) FILTER (
--             WHERE rating_before IS NULL
--                OR rating_after IS NULL
--                OR rating_change IS NULL
--         ) AS null_records,
--         COUNT(*) FILTER (
--             WHERE ABS(
--                 (rating_after - rating_before) - rating_change
--             ) > 0.0001
--         ) AS arithmetic_errors
--     FROM bundesliga.elo_rating
-- )
-- SELECT
--     r.total_records,
--     r.total_matches,
--     r.total_teams,
--     r.null_records,
--     r.arithmetic_errors,
--     COUNT(*) FILTER (
--         WHERE m.team_records <> 2
--     ) AS matches_without_two_team_records,
--     COUNT(*) FILTER (
--         WHERE ABS(m.net_rating_change) > 0.0001
--     ) AS non_zero_sum_matches
-- FROM record_audit r
-- CROSS JOIN match_audit m
-- GROUP BY
--     r.total_records,
--     r.total_matches,
--     r.total_teams,
--     r.null_records,
--     r.arithmetic_errors;


-- 1. Check numeric precision and scale
-- SELECT
--     column_name,
--     data_type,
--     numeric_precision,
--     numeric_scale
-- FROM information_schema.columns
-- WHERE table_schema = 'bundesliga'
--   AND table_name = 'elo_rating'
--   AND column_name IN (
--       'rating_before',
--       'rating_after',
--       'rating_change'
--   )
-- ORDER BY column_name;


-- -- 2. Measure actual arithmetic differences
-- SELECT
--     COUNT(*) AS total_records,

--     COUNT(*) FILTER (
--         WHERE ABS(
--             (rating_after - rating_before) - rating_change
--         ) > 0.0001
--     ) AS mismatches,

--     ROUND(
--         MAX(ABS(
--             (rating_after - rating_before) - rating_change
--         )), 8
--     ) AS maximum_difference,

--     ROUND(
--         AVG(ABS(
--             (rating_after - rating_before) - rating_change
--         )), 8
--     ) AS average_difference

-- FROM bundesliga.elo_rating;



-- SELECT
--     column_name,
--     data_type,
--     numeric_precision,
--     numeric_scale
-- FROM information_schema.columns
-- WHERE table_schema = 'bundesliga'
--   AND table_name = 'elo_rating'
--   AND column_name IN (
--       'rating_before',
--       'rating_after',
--       'rating_change'
--   )
-- ORDER BY column_name;

-- ALTER TABLE bundesliga.elo_rating
-- ALTER COLUMN rating_before TYPE NUMERIC(12,6),
-- ALTER COLUMN rating_after TYPE NUMERIC(12,6),
-- ALTER COLUMN rating_change TYPE NUMERIC(12,6);


-- SELECT
--     COUNT(*) AS total_records,

--     COUNT(*) FILTER (
--         WHERE ABS(
--             (rating_after - rating_before) - rating_change
--         ) > 0.000001
--     ) AS arithmetic_errors,

--     ROUND(
--         MAX(ABS(
--             (rating_after - rating_before) - rating_change
--         )), 8
--     ) AS maximum_difference,

--     COUNT(*) FILTER (
--         WHERE rating_before IS NULL
--            OR rating_after IS NULL
--            OR rating_change IS NULL
--     ) AS null_records

-- FROM bundesliga.elo_rating;


-- WITH rating_sequence AS (
--     SELECT
--         er.team_id,
--         er.match_id,
--         fm.kickoff_utc,
--         er.rating_before,
--         er.rating_after,

--         LAG(er.rating_after) OVER (
--             PARTITION BY er.team_id
--             ORDER BY fm.kickoff_utc, er.match_id
--         ) AS previous_rating_after

--     FROM bundesliga.elo_rating er
--     JOIN bundesliga.fact_match fm
--         ON fm.match_id = er.match_id
-- )
-- SELECT
--     COUNT(*) FILTER (
--         WHERE previous_rating_after IS NOT NULL
--     ) AS consecutive_transitions,

--     COUNT(*) FILTER (
--         WHERE previous_rating_after IS NOT NULL
--           AND ABS(rating_before - previous_rating_after) > 0.000001
--     ) AS broken_transitions,

--     ROUND(
--         MAX(ABS(rating_before - previous_rating_after))
--         FILTER (WHERE previous_rating_after IS NOT NULL),
--         6
--     ) AS maximum_transition_difference

-- FROM rating_sequence;


-- SELECT
--     COUNT(*) AS total_matches,
--     COUNT(*) FILTER (
--         WHERE home_goals_ft > away_goals_ft
--     ) AS home_wins,
--     COUNT(*) FILTER (
--         WHERE home_goals_ft = away_goals_ft
--     ) AS draws,
--     COUNT(*) FILTER (
--         WHERE home_goals_ft < away_goals_ft
--     ) AS away_wins,
--     COUNT(*) FILTER (
--         WHERE kickoff_utc IS NULL
--     ) AS missing_kickoff
-- FROM bundesliga.fact_match
-- WHERE is_finished IS TRUE
--   AND home_goals_ft IS NOT NULL
--   AND away_goals_ft IS NOT NULL;


SELECT
    ordinal_position,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema = 'bundesliga'
  AND table_name = 'fact_match'
ORDER BY ordinal_position;