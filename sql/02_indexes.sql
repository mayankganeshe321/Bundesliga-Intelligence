-- SET search_path TO bundesliga, public;

-- CREATE INDEX IF NOT EXISTS idx_match_league_season
-- ON fact_match(league_shortcut, season_start_year);

-- CREATE INDEX IF NOT EXISTS idx_match_kickoff
-- ON fact_match(kickoff_utc);

-- CREATE INDEX IF NOT EXISTS idx_match_home_team
-- ON fact_match(home_team_id);

-- CREATE INDEX IF NOT EXISTS idx_match_away_team
-- ON fact_match(away_team_id);

-- CREATE INDEX IF NOT EXISTS idx_match_venue
-- ON fact_match(venue_id);

-- CREATE INDEX IF NOT EXISTS idx_goal_match
-- ON fact_goal(match_id);

-- CREATE INDEX IF NOT EXISTS idx_goal_scoring_team
-- ON fact_goal(scoring_team_id);

-- CREATE INDEX IF NOT EXISTS idx_goal_season
-- ON fact_goal(league_shortcut, season_start_year);

-- CREATE INDEX IF NOT EXISTS idx_elo_team
-- ON elo_rating(team_id);

-- CREATE INDEX IF NOT EXISTS idx_elo_match
-- ON elo_rating(match_id);

-- CREATE INDEX IF NOT EXISTS idx_simulation_season
-- ON sim_results(league_shortcut, season_start_year);

-- CREATE INDEX IF NOT EXISTS idx_dq_checked_at
-- ON dq_results(checked_at);


-- SELECT
--     schemaname,
--     tablename
-- FROM pg_tables
-- WHERE schemaname = 'bundesliga'
-- ORDER BY tablename;

-- Verify indexes
-- SELECT
--     tablename,
--     indexname
-- FROM pg_indexes
-- WHERE schemaname = 'bundesliga'
-- ORDER BY tablename, indexname;

-- -- Verify analytical view
-- SELECT
--     table_name
-- FROM information_schema.views
-- WHERE table_schema = 'bundesliga';


SELECT
    (SELECT COUNT(*)
     FROM pg_tables
     WHERE schemaname = 'bundesliga') AS total_tables,

    (SELECT COUNT(*)
     FROM pg_indexes
     WHERE schemaname = 'bundesliga') AS total_indexes,

    (SELECT COUNT(*)
     FROM information_schema.views
     WHERE table_schema = 'bundesliga') AS total_views;