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

SELECT
    COUNT(*) AS exported_rows,
    COUNT(DISTINCT (league_shortcut, season_start_year)) AS covered_league_seasons,
    COUNT(*) FILTER (WHERE goal_getter_id <= 0) AS invalid_player_ids,
    COUNT(*) FILTER (WHERE scorer_rank < 1 OR scorer_rank > 10) AS invalid_ranks,
    COUNT(*) FILTER (WHERE penalty_goals > total_goals OR penalty_goals < 0) AS invalid_penalty_counts,
    COUNT(*) FILTER (
        WHERE penalty_goal_share_pct <>
        ROUND(100.0 * penalty_goals / NULLIF(total_goals, 0), 2)
    ) AS incorrect_penalty_percentages
FROM analysis_07_export_audit;

WITH canonical_names AS (
    SELECT
        goal_getter_id,
        MAX(NULLIF(BTRIM(REGEXP_REPLACE(goal_getter_name, '\s+', ' ', 'g')), '')) AS player_name
    FROM bundesliga.fact_goal
    WHERE goal_getter_id > 0
    GROUP BY goal_getter_id
),
scorer_totals AS (
    SELECT
        g.league_shortcut,
        g.season_start_year,
        g.goal_getter_id,
        COALESCE(n.player_name, 'Unknown player ID ' || g.goal_getter_id::text) AS player_name,
        COUNT(*) AS total_goals,
        COUNT(*) FILTER (WHERE g.is_penalty = TRUE) AS penalty_goals
    FROM bundesliga.fact_goal g
    LEFT JOIN canonical_names n ON n.goal_getter_id = g.goal_getter_id
    WHERE g.goal_getter_id > 0
    GROUP BY g.league_shortcut, g.season_start_year, g.goal_getter_id, n.player_name
),
expected AS (
    SELECT
        league_shortcut,
        season_start_year,
        RANK() OVER (
            PARTITION BY league_shortcut, season_start_year
            ORDER BY total_goals DESC
        ) AS scorer_rank,
        goal_getter_id,
        player_name,
        total_goals,
        penalty_goals,
        ROUND(100.0 * penalty_goals / NULLIF(total_goals, 0), 2) AS penalty_goal_share_pct
    FROM scorer_totals
),
differences AS (
    (SELECT * FROM expected WHERE scorer_rank <= 10
     EXCEPT ALL
     SELECT * FROM analysis_07_export_audit)
    UNION ALL
    (SELECT * FROM analysis_07_export_audit
     EXCEPT ALL
     SELECT * FROM expected WHERE scorer_rank <= 10)
)
SELECT COUNT(*) AS source_vs_export_mismatches
FROM differences;

SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS exported_players,
    MAX(total_goals) AS leading_scorer_goals
FROM analysis_07_export_audit
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;
