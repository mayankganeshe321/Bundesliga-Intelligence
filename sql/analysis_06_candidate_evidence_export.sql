DROP TABLE IF EXISTS candidate_export;

CREATE TEMP TABLE candidate_export AS
WITH ordered_events AS (
    SELECT
        g.*,
        LAG(g.score_team1) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS prev_team1,
        LAG(g.score_team2) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS prev_team2
    FROM bundesliga.fact_goal g
    WHERE g.match_minute IS NOT NULL
),
ranked_late AS (
    SELECT
        g.*,
        m.home_goals_ft,
        m.away_goals_ft,
        m.home_team_id AS match_home_team_id,
        m.away_team_id AS match_away_team_id,
        ROW_NUMBER() OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute DESC, g.goal_id DESC
        ) AS rn
    FROM ordered_events g
    JOIN bundesliga.fact_match m
        ON m.match_id = g.match_id
    WHERE g.match_minute > 85
),
last_late AS (
    SELECT *
    FROM ranked_late
    WHERE rn = 1
),
missing_quality AS (
    SELECT match_id, COUNT(*) AS missing_events
    FROM bundesliga.fact_goal
    WHERE match_minute IS NULL
    GROUP BY match_id
),
transition_quality AS (
    SELECT
        match_id,
        COUNT(*) FILTER (
            WHERE prev_team1 IS NOT NULL
              AND prev_team2 IS NOT NULL
              AND NOT (
                  (score_team1 = prev_team1 + 1 AND score_team2 = prev_team2)
                  OR
                  (score_team1 = prev_team1 AND score_team2 = prev_team2 + 1)
              )
        ) AS nonstandard_transitions
    FROM ordered_events
    GROUP BY match_id
),
same_minute_quality AS (
    SELECT match_id, COUNT(*) AS same_minute_groups
    FROM (
        SELECT match_id, match_minute
        FROM bundesliga.fact_goal
        WHERE match_minute IS NOT NULL
        GROUP BY match_id, match_minute
        HAVING COUNT(*) > 1
    ) x
    GROUP BY match_id
),
classified AS (
    SELECT
        l.*,
        CASE
            WHEN l.prev_team1 > l.prev_team2 THEN 'HOME_WIN'
            WHEN l.prev_team1 < l.prev_team2 THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS previous_outcome,
        CASE
            WHEN l.score_team1 > l.score_team2 THEN 'HOME_WIN'
            WHEN l.score_team1 < l.score_team2 THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS late_outcome,
        CASE
            WHEN l.home_goals_ft > l.away_goals_ft THEN 'HOME_WIN'
            WHEN l.home_goals_ft < l.away_goals_ft THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS ft_outcome,
        COALESCE(m.missing_events, 0) AS missing_minute_events,
        COALESCE(t.nonstandard_transitions, 0) AS nonstandard_transitions,
        COALESCE(s.same_minute_groups, 0) AS same_minute_groups
    FROM last_late l
    LEFT JOIN missing_quality m ON m.match_id = l.match_id
    LEFT JOIN transition_quality t ON t.match_id = l.match_id
    LEFT JOIN same_minute_quality s ON s.match_id = l.match_id
)
SELECT
    league_shortcut,
    season_start_year,
    match_id,
    goal_id AS late_goal_id,
    match_minute AS late_goal_minute,
    match_home_team_id AS home_team_id,
    match_away_team_id AS away_team_id,
    goal_getter_name,
    scoring_team_id,
    is_own_goal,
    is_overtime,
    prev_team1 AS previous_home_score,
    prev_team2 AS previous_away_score,
    score_team1 AS late_home_score,
    score_team2 AS late_away_score,
    home_goals_ft,
    away_goals_ft,
    previous_outcome,
    late_outcome,
    ft_outcome,
    missing_minute_events,
    nonstandard_transitions,
    same_minute_groups,
    CASE
        WHEN missing_minute_events = 0
         AND nonstandard_transitions = 0
         AND same_minute_groups = 0
        THEN 'CLEAN_SEQUENCE_CANDIDATE'
        ELSE 'FLAGGED_SEQUENCE_CANDIDATE'
    END AS reliability_status
FROM classified
WHERE prev_team1 IS NOT NULL
  AND prev_team2 IS NOT NULL
  AND previous_outcome <> late_outcome
  AND late_outcome = ft_outcome;

\copy (SELECT * FROM candidate_export ORDER BY league_shortcut, match_id) TO 'reports/analysis_06/late_result_change_candidates.csv' WITH (FORMAT CSV, HEADER TRUE)
