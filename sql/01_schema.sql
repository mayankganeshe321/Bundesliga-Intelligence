CREATE SCHEMA IF NOT EXISTS bundesliga;

SET search_path TO bundesliga, public;

-- ============================================================
-- DIMENSIONS
-- ============================================================

CREATE TABLE IF NOT EXISTS dim_league (
    league_shortcut VARCHAR(10) PRIMARY KEY,
    league_name     VARCHAR(100) NOT NULL,
    tier            SMALLINT NOT NULL CHECK (tier IN (1, 2))
);

CREATE TABLE IF NOT EXISTS dim_team (
    team_id    INTEGER PRIMARY KEY,
    team_name  VARCHAR(100) NOT NULL,
    short_name VARCHAR(50),
    icon_url   VARCHAR(300)
);

CREATE TABLE IF NOT EXISTS dim_venue (
    venue_id                  INTEGER PRIMARY KEY,
    city                      VARCHAR(100),
    stadium                   VARCHAR(150),
    city_key                  VARCHAR(100),
    stadium_key               VARCHAR(150),
    canonical_stadium         VARCHAR(150),
    city_cleaned              VARCHAR(100),
    city_standardized         VARCHAR(100),
    city_standardization_status VARCHAR(50),
    canonical_city            VARCHAR(100),
    city_resolution_status    VARCHAR(50),
    mapping_status            VARCHAR(50),
    canonical_name_match      BOOLEAN
);

-- ============================================================
-- FACTS
-- ============================================================

CREATE TABLE IF NOT EXISTS fact_match (
    match_id          INTEGER PRIMARY KEY,
    league_shortcut   VARCHAR(10) NOT NULL REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT NOT NULL CHECK (season_start_year BETWEEN 2010 AND 2026),
    matchday          SMALLINT NOT NULL CHECK (matchday BETWEEN 1 AND 34),
    kickoff_utc       TIMESTAMPTZ NOT NULL,
    home_team_id      INTEGER NOT NULL REFERENCES dim_team(team_id),
    away_team_id      INTEGER NOT NULL REFERENCES dim_team(team_id),
    home_goals_ht     SMALLINT,
    away_goals_ht     SMALLINT,
    home_goals_ft     SMALLINT,
    away_goals_ft     SMALLINT,
    is_finished       BOOLEAN NOT NULL,
    attendance        INTEGER,
    venue_id          INTEGER REFERENCES dim_venue(venue_id),
    last_update_utc   TIMESTAMPTZ,

    CONSTRAINT chk_different_teams CHECK (home_team_id <> away_team_id),
    CONSTRAINT chk_nonnegative_scores CHECK (
        (home_goals_ht IS NULL OR home_goals_ht >= 0)
        AND (away_goals_ht IS NULL OR away_goals_ht >= 0)
        AND (home_goals_ft IS NULL OR home_goals_ft >= 0)
        AND (away_goals_ft IS NULL OR away_goals_ft >= 0)
    ),
    CONSTRAINT chk_nonnegative_attendance CHECK (attendance IS NULL OR attendance >= 0),
    CONSTRAINT uq_fact_match_fixture UNIQUE (league_shortcut, season_start_year, home_team_id, away_team_id)
);

CREATE TABLE IF NOT EXISTS fact_goal (
    goal_id          INTEGER PRIMARY KEY,
    match_id         INTEGER NOT NULL REFERENCES fact_match(match_id),
    minute           SMALLINT,
    scorer_id        INTEGER,
    scorer_name      VARCHAR(100),
    score_home_after SMALLINT NOT NULL,
    score_away_after SMALLINT NOT NULL,
    is_penalty       BOOLEAN NOT NULL DEFAULT FALSE,
    is_own_goal      BOOLEAN NOT NULL DEFAULT FALSE,
    is_overtime      BOOLEAN NOT NULL DEFAULT FALSE,
    league_shortcut  VARCHAR(10) NOT NULL REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT NOT NULL,
    home_team_id     INTEGER REFERENCES dim_team(team_id),
    away_team_id     INTEGER REFERENCES dim_team(team_id),
    scoring_team_id  INTEGER REFERENCES dim_team(team_id),
    comment          TEXT,

    CONSTRAINT chk_goal_nonnegative CHECK (
        (minute IS NULL OR minute >= 0)
        AND score_home_after >= 0
        AND score_away_after >= 0
    )
);

-- ============================================================
-- VALIDATION AGAINST OFFICIAL OPENLIGADB TABLE
-- ============================================================

CREATE TABLE IF NOT EXISTS table_validation (
    league_shortcut VARCHAR(10) NOT NULL REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT NOT NULL,
    team_id         INTEGER NOT NULL REFERENCES dim_team(team_id),
    official_points INTEGER,
    computed_points INTEGER NOT NULL,
    points_diff     INTEGER,
    official_position SMALLINT,
    computed_position SMALLINT,
    checked_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (league_shortcut, season_start_year, team_id)
);

ALTER TABLE bundesliga.table_validation ALTER COLUMN official_points DROP NOT NULL;
ALTER TABLE bundesliga.table_validation ALTER COLUMN points_diff DROP NOT NULL;

-- ============================================================
-- ELO RATINGS
-- ============================================================

CREATE TABLE IF NOT EXISTS elo_rating (
    team_id         INTEGER NOT NULL REFERENCES dim_team(team_id),
    match_id        INTEGER NOT NULL REFERENCES fact_match(match_id),
    rating_before   NUMERIC(10,3) NOT NULL,
    rating_after    NUMERIC(10,3) NOT NULL,
    k_factor        NUMERIC(10,3) NOT NULL,
    rating_change   NUMERIC(10,3) NOT NULL DEFAULT 0,
    calculated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (match_id, team_id),
    CONSTRAINT chk_elo_bounds CHECK (
        rating_before BETWEEN 1000 AND 2200
        AND rating_after BETWEEN 1000 AND 2200
        AND k_factor > 0
    )
);

-- ============================================================
-- MONTE CARLO SEASON SIMULATIONS
-- ============================================================

CREATE TABLE IF NOT EXISTS sim_results (
    league_shortcut   VARCHAR(10) NOT NULL REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT NOT NULL,
    as_of_matchday    SMALLINT NOT NULL CHECK (as_of_matchday BETWEEN 0 AND 34),
    team_id           INTEGER NOT NULL REFERENCES dim_team(team_id),
    expected_points   NUMERIC(5,1) NOT NULL,
    p_title           NUMERIC(5,4) NOT NULL,
    p_top4            NUMERIC(5,4) NOT NULL,
    p_relegation      NUMERIC(5,4) NOT NULL,
    n_sims            INTEGER NOT NULL CHECK (n_sims > 0),
    run_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (league_shortcut, season_start_year, as_of_matchday, team_id),
    CONSTRAINT chk_sim_probabilities CHECK (
        p_title BETWEEN 0 AND 1
        AND p_top4 BETWEEN 0 AND 1
        AND p_relegation BETWEEN 0 AND 1
    )
);

-- ============================================================
-- MODEL ARTIFACTS (backtest, Brier score, calibration)
-- ============================================================

CREATE TABLE IF NOT EXISTS model_params (
    param_key   VARCHAR(50) PRIMARY KEY,
    param_value NUMERIC(14,8) NOT NULL,
    notes       TEXT,
    fitted_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS backtest_predictions (
    match_id              INTEGER PRIMARY KEY REFERENCES fact_match(match_id),
    season_start_year     SMALLINT NOT NULL,
    league_shortcut       VARCHAR(10) NOT NULL REFERENCES dim_league(league_shortcut),
    kickoff_utc           TIMESTAMPTZ NOT NULL,
    actual                SMALLINT NOT NULL CHECK (actual IN (0, 1, 2)),
    elo_home_probability  NUMERIC(8,6) NOT NULL,
    elo_draw_probability  NUMERIC(8,6) NOT NULL,
    elo_away_probability  NUMERIC(8,6) NOT NULL,
    baseline_home_probability NUMERIC(8,6) NOT NULL,
    baseline_draw_probability NUMERIC(8,6) NOT NULL,
    baseline_away_probability NUMERIC(8,6) NOT NULL
);

CREATE TABLE IF NOT EXISTS model_metrics (
    model_name  VARCHAR(50) NOT NULL,
    data_split  VARCHAR(10) NOT NULL CHECK (data_split IN ('TRAIN', 'TEST')),
    brier_score NUMERIC(10,6) NOT NULL,
    log_loss    NUMERIC(10,6) NOT NULL,
    accuracy    NUMERIC(8,5) NOT NULL,
    matches     INTEGER NOT NULL,
    PRIMARY KEY (model_name, data_split)
);

CREATE TABLE IF NOT EXISTS calibration_bins (
    model_name              VARCHAR(50) NOT NULL,
    outcome                 VARCHAR(10) NOT NULL CHECK (outcome IN ('HOME_WIN', 'DRAW', 'AWAY_WIN')),
    probability_bin         VARCHAR(10) NOT NULL,
    matches                 INTEGER NOT NULL,
    mean_predicted_prob     NUMERIC(8,5) NOT NULL,
    observed_frequency      NUMERIC(8,5) NOT NULL,
    absolute_gap            NUMERIC(8,5) NOT NULL,
    PRIMARY KEY (model_name, outcome, probability_bin)
);

-- ============================================================
-- MART TABLES (refreshed only when ERROR DQ rules pass)
-- ============================================================

CREATE TABLE IF NOT EXISTS mart_standings (
    league_shortcut   VARCHAR(10) NOT NULL REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT NOT NULL,
    team_id           INTEGER NOT NULL REFERENCES dim_team(team_id),
    position          SMALLINT NOT NULL,
    played            SMALLINT NOT NULL,
    won               SMALLINT NOT NULL,
    drawn             SMALLINT NOT NULL,
    lost              SMALLINT NOT NULL,
    goals_for         SMALLINT NOT NULL,
    goals_against     SMALLINT NOT NULL,
    goal_difference   SMALLINT NOT NULL,
    points            SMALLINT NOT NULL,
    is_champion       BOOLEAN NOT NULL DEFAULT FALSE,
    refreshed_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (league_shortcut, season_start_year, team_id)
);

CREATE TABLE IF NOT EXISTS mart_elo_latest (
    team_id       INTEGER PRIMARY KEY REFERENCES dim_team(team_id),
    rating_after  NUMERIC(10,3) NOT NULL,
    match_id      INTEGER NOT NULL REFERENCES fact_match(match_id),
    kickoff_utc   TIMESTAMPTZ NOT NULL,
    refreshed_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ============================================================
-- SHARED PIPELINE TABLES
-- ============================================================

CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pipeline_step  VARCHAR(100) NOT NULL,
    started_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at    TIMESTAMPTZ,
    status         VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    rows_extracted INT,
    rows_loaded    INT,
    watermark      TEXT,
    error_message  TEXT
);

CREATE TABLE IF NOT EXISTS dq_results (
    check_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id       BIGINT REFERENCES etl_run_log(run_id),
    rule_name    VARCHAR(150) NOT NULL,
    table_name   VARCHAR(100) NOT NULL,
    severity     VARCHAR(10) NOT NULL CHECK (severity IN ('ERROR', 'WARN')),
    passed       BOOLEAN NOT NULL,
    failed_rows  INT NOT NULL DEFAULT 0,
    checked_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ============================================================
-- TEAM-MATCH VIEW (two rows per match)
-- ============================================================

CREATE OR REPLACE VIEW fact_team_match AS
SELECT
    match_id,
    league_shortcut,
    season_start_year,
    matchday,
    kickoff_utc,
    home_team_id AS team_id,
    away_team_id AS opponent_team_id,
    'HOME'::VARCHAR(4) AS match_role,
    home_goals_ft AS goals_scored,
    away_goals_ft AS goals_conceded,
    venue_id,
    attendance,
    CASE
        WHEN home_goals_ft > away_goals_ft THEN 'WIN'
        WHEN home_goals_ft = away_goals_ft THEN 'DRAW'
        WHEN home_goals_ft < away_goals_ft THEN 'LOSS'
        ELSE 'UNKNOWN'
    END AS result,
    CASE
        WHEN home_goals_ft > away_goals_ft THEN 3
        WHEN home_goals_ft = away_goals_ft THEN 1
        ELSE 0
    END AS points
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
    'AWAY'::VARCHAR(4) AS match_role,
    away_goals_ft AS goals_scored,
    home_goals_ft AS goals_conceded,
    venue_id,
    attendance,
    CASE
        WHEN away_goals_ft > home_goals_ft THEN 'WIN'
        WHEN away_goals_ft = home_goals_ft THEN 'DRAW'
        WHEN away_goals_ft < home_goals_ft THEN 'LOSS'
        ELSE 'UNKNOWN'
    END AS result,
    CASE
        WHEN away_goals_ft > home_goals_ft THEN 3
        WHEN away_goals_ft = home_goals_ft THEN 1
        ELSE 0
    END AS points
FROM fact_match;
