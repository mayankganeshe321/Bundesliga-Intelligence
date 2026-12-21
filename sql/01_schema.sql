CREATE SCHEMA IF NOT EXISTS bundesliga;

SET search_path TO bundesliga, public;

-- ==========================================
-- 1. DIMENSION TABLES
-- ==========================================

CREATE TABLE IF NOT EXISTS dim_league (
    league_shortcut VARCHAR(10) PRIMARY KEY,
    league_name VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_team (
    team_id INTEGER PRIMARY KEY,
    team_name VARCHAR(150) NOT NULL,
    short_name VARCHAR(100) NOT NULL,
    icon_url TEXT
);

CREATE TABLE IF NOT EXISTS dim_venue (
    venue_id INTEGER PRIMARY KEY,
    city TEXT,
    stadium TEXT,
    city_key TEXT,
    stadium_key TEXT,
    canonical_stadium TEXT,
    city_cleaned TEXT,
    city_standardized TEXT,
    city_standardization_status TEXT,
    canonical_city TEXT,
    city_resolution_status TEXT,
    mapping_status TEXT,
    canonical_name_match BOOLEAN
);

-- ==========================================
-- 2. FACT MATCH
-- ==========================================

CREATE TABLE IF NOT EXISTS fact_match (
    match_id BIGINT PRIMARY KEY,
    league_shortcut VARCHAR(10) NOT NULL
        REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT NOT NULL,
    matchday SMALLINT,
    kickoff_utc TIMESTAMPTZ,
    home_team_id INTEGER NOT NULL REFERENCES dim_team(team_id),
    away_team_id INTEGER NOT NULL REFERENCES dim_team(team_id),
    home_goals_ht SMALLINT,
    away_goals_ht SMALLINT,
    home_goals_ft SMALLINT,
    away_goals_ft SMALLINT,
    is_finished BOOLEAN,
    attendance INTEGER,
    venue_id INTEGER REFERENCES dim_venue(venue_id),
    last_update_utc TIMESTAMPTZ,

    CONSTRAINT chk_different_teams
        CHECK (home_team_id <> away_team_id),

    CONSTRAINT chk_nonnegative_attendance
        CHECK (attendance IS NULL OR attendance >= 0),

    CONSTRAINT chk_nonnegative_scores
        CHECK (
            (home_goals_ft IS NULL OR home_goals_ft >= 0)
            AND
            (away_goals_ft IS NULL OR away_goals_ft >= 0)
        )
);

-- ==========================================
-- 3. FACT GOAL
-- ==========================================

CREATE TABLE IF NOT EXISTS fact_goal (
    goal_id BIGINT PRIMARY KEY,
    match_id BIGINT NOT NULL REFERENCES fact_match(match_id),
    league_shortcut VARCHAR(10) NOT NULL
        REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT NOT NULL,

    home_team_id INTEGER REFERENCES dim_team(team_id),
    away_team_id INTEGER REFERENCES dim_team(team_id),
    scoring_team_id INTEGER REFERENCES dim_team(team_id),

    goal_getter_id BIGINT,
    goal_getter_name TEXT,
    match_minute SMALLINT,
    score_team1 SMALLINT,
    score_team2 SMALLINT,

    is_penalty BOOLEAN,
    is_own_goal BOOLEAN,
    is_overtime BOOLEAN,
    comment TEXT,

    CONSTRAINT chk_goal_minute
        CHECK (match_minute IS NULL OR match_minute >= 0)
);

-- ==========================================
-- 4. TABLE VALIDATION
-- ==========================================

CREATE TABLE IF NOT EXISTS table_validation (
    validation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    league_shortcut VARCHAR(10) REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT,
    team_id INTEGER REFERENCES dim_team(team_id),
    position SMALLINT,
    points INTEGER,
    played INTEGER,
    won INTEGER,
    drawn INTEGER,
    lost INTEGER,
    goals_for INTEGER,
    goals_against INTEGER,
    goal_difference INTEGER,
    validation_status TEXT,
    validated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- ==========================================
-- 5. ELO RATINGS
-- ==========================================

CREATE TABLE IF NOT EXISTS elo_rating (
    elo_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    match_id BIGINT REFERENCES fact_match(match_id),
    team_id INTEGER NOT NULL REFERENCES dim_team(team_id),
    rating_before NUMERIC(10,3),
    rating_after NUMERIC(10,3),
    rating_change NUMERIC(10,3),
    calculated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- ==========================================
-- 6. SIMULATION RESULTS
-- ==========================================

CREATE TABLE IF NOT EXISTS sim_results (
    simulation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    league_shortcut VARCHAR(10) REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT,
    team_id INTEGER REFERENCES dim_team(team_id),
    simulation_run_id UUID,
    simulated_position NUMERIC(8,3),
    title_probability NUMERIC(8,5),
    top_four_probability NUMERIC(8,5),
    relegation_probability NUMERIC(8,5),
    simulated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- ==========================================
-- 7. ETL EXECUTION LOG
-- ==========================================

CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    process_name TEXT NOT NULL,
    status TEXT NOT NULL,
    records_processed BIGINT DEFAULT 0,
    started_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    error_message TEXT
);

-- ==========================================
-- 8. DATA QUALITY RESULTS
-- ==========================================

CREATE TABLE IF NOT EXISTS dq_results (
    dq_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    check_name TEXT NOT NULL,
    table_name TEXT NOT NULL,
    severity VARCHAR(20) NOT NULL,
    issue_count BIGINT NOT NULL DEFAULT 0,
    details JSONB,
    checked_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- ==========================================
-- 9. TEAM MATCH ANALYTICAL VIEW
-- ==========================================

CREATE OR REPLACE VIEW fact_team_match AS

SELECT
    match_id,
    league_shortcut,
    season_start_year,
    matchday,
    kickoff_utc,
    home_team_id AS team_id,
    away_team_id AS opponent_team_id,
    'HOME'::VARCHAR(5) AS match_role,
    home_goals_ft AS goals_scored,
    away_goals_ft AS goals_conceded,
    venue_id,
    CASE
        WHEN home_goals_ft > away_goals_ft THEN 'WIN'
        WHEN home_goals_ft = away_goals_ft THEN 'DRAW'
        WHEN home_goals_ft < away_goals_ft THEN 'LOSS'
        ELSE 'UNKNOWN'
    END AS result
FROM fact_match

UNION ALL

SELECT
    match_id,
    league_shortcut,
    season_start_year,
    matchday,
    kickoff_utc,
    away_team_id AS team_id,
    home_team_id AS opponent_team_id,
    'AWAY'::VARCHAR(5) AS match_role,
    away_goals_ft AS goals_scored,
    home_goals_ft AS goals_conceded,
    venue_id,
    CASE
        WHEN away_goals_ft > home_goals_ft THEN 'WIN'
        WHEN away_goals_ft = home_goals_ft THEN 'DRAW'
        WHEN away_goals_ft < home_goals_ft THEN 'LOSS'
        ELSE 'UNKNOWN'
    END AS result
FROM fact_match;

