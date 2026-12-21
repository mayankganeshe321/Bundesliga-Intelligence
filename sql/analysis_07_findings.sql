CREATE TEMP TABLE analysis_07_export_audit (
    league_shortcut TEXT,
    season_start_year INTEGER,
    scorer_rank BIGINT,
    goal_getter_id BIGINT,
    player_name TEXT,
    total_goals BIGINT,
    penalty_goals BIGINT,
    penalty_goal_share_pct NUMERIC
);

\copy analysis_07_export_audit FROM 'reports/analysis_07/top_10_scorers_per_season.csv' WITH (FORMAT CSV, HEADER TRUE);

\copy (SELECT league_shortcut, season_start_year, scorer_rank, goal_getter_id, player_name, total_goals, penalty_goals, penalty_goal_share_pct FROM analysis_07_export_audit WHERE scorer_rank = 1 ORDER BY league_shortcut, season_start_year, player_name) TO 'reports/analysis_07/season_top_scorers.csv' WITH (FORMAT CSV, HEADER TRUE);

SELECT
    league_shortcut,
    season_start_year,
    scorer_rank,
    player_name,
    total_goals,
    penalty_goals,
    penalty_goal_share_pct
FROM analysis_07_export_audit
WHERE scorer_rank = 1
ORDER BY league_shortcut, season_start_year, player_name;

SELECT
    league_shortcut,
    season_start_year,
    player_name,
    total_goals,
    penalty_goals,
    penalty_goal_share_pct
FROM analysis_07_export_audit
WHERE total_goals >= 5
ORDER BY penalty_goal_share_pct DESC, total_goals DESC
LIMIT 20;

WITH goal_coverage AS (
    SELECT
        league_shortcut,
        season_start_year,
        COUNT(*) AS all_goal_events,
        COUNT(*) FILTER (WHERE goal_getter_id > 0) AS identified_goal_events,
        COUNT(*) FILTER (WHERE goal_getter_id = 0) AS unidentified_goal_events
    FROM bundesliga.fact_goal
    GROUP BY league_shortcut, season_start_year
)
SELECT
    league_shortcut,
    season_start_year,
    all_goal_events,
    identified_goal_events,
    unidentified_goal_events,
    ROUND(100.0 * identified_goal_events / NULLIF(all_goal_events, 0), 2) AS identified_goal_coverage_pct
FROM goal_coverage
ORDER BY league_shortcut, season_start_year;

SELECT
    league_shortcut,
    COUNT(*) AS top_10_scorer_records,
    SUM(total_goals) AS top_10_identified_goals,
    SUM(penalty_goals) AS top_10_penalty_goals,
    ROUND(100.0 * SUM(penalty_goals) / NULLIF(SUM(total_goals), 0), 2) AS top_10_penalty_share_pct
FROM analysis_07_export_audit
GROUP BY league_shortcut
ORDER BY league_shortcut;
