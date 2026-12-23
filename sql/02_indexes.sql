SET search_path TO bundesliga, public;

CREATE INDEX IF NOT EXISTS idx_match_league_season
    ON fact_match (league_shortcut, season_start_year);
CREATE INDEX IF NOT EXISTS idx_match_season_matchday
    ON fact_match (season_start_year, matchday);
CREATE INDEX IF NOT EXISTS idx_match_kickoff
    ON fact_match (kickoff_utc);
CREATE INDEX IF NOT EXISTS idx_match_home_team
    ON fact_match (home_team_id);
CREATE INDEX IF NOT EXISTS idx_match_away_team
    ON fact_match (away_team_id);
CREATE INDEX IF NOT EXISTS idx_match_venue
    ON fact_match (venue_id);
CREATE INDEX IF NOT EXISTS idx_match_updated
    ON fact_match (last_update_utc);

CREATE INDEX IF NOT EXISTS idx_goal_match
    ON fact_goal (match_id);
CREATE INDEX IF NOT EXISTS idx_goal_scorer
    ON fact_goal (scorer_id);
CREATE INDEX IF NOT EXISTS idx_goal_scorer_name
    ON fact_goal (scorer_name);
CREATE INDEX IF NOT EXISTS idx_goal_minute
    ON fact_goal (minute);
CREATE INDEX IF NOT EXISTS idx_goal_league_season
    ON fact_goal (league_shortcut, season_start_year);

CREATE INDEX IF NOT EXISTS idx_elo_team
    ON elo_rating (team_id);
CREATE INDEX IF NOT EXISTS idx_elo_match
    ON elo_rating (match_id);

CREATE INDEX IF NOT EXISTS idx_sim_season_matchday
    ON sim_results (league_shortcut, season_start_year, as_of_matchday);

CREATE INDEX IF NOT EXISTS idx_validation_exception
    ON table_validation (points_diff) WHERE points_diff <> 0;

CREATE INDEX IF NOT EXISTS idx_dq_checked_at
    ON dq_results (checked_at DESC);
CREATE INDEX IF NOT EXISTS idx_run_log_started
    ON etl_run_log (started_at DESC);

CREATE INDEX IF NOT EXISTS idx_mart_standings_season
    ON mart_standings (league_shortcut, season_start_year, position);

CREATE INDEX IF NOT EXISTS idx_match_home_kickoff_cover
    ON fact_match (home_team_id, kickoff_utc, match_id);
CREATE INDEX IF NOT EXISTS idx_match_away_kickoff_cover
    ON fact_match (away_team_id, kickoff_utc, match_id);
CREATE INDEX IF NOT EXISTS idx_goal_match_minute_cover
    ON fact_goal (match_id, minute, goal_id);
