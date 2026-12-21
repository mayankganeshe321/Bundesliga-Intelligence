WITH late_events AS (
    SELECT
        g.match_id,
        g.goal_id,
        g.match_minute,
        g.score_team1,
        g.score_team2,
        ROW_NUMBER() OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute DESC, g.goal_id DESC
        ) AS reverse_event_order
    FROM bundesliga.fact_goal g
    WHERE g.match_minute > 85
),
match_event_summary AS (
    SELECT
        match_id,
        COUNT(*) AS late_goal_events,
        COUNT(*) FILTER (
            WHERE score_team1 IS NULL OR score_team2 IS NULL
        ) AS missing_score_events,
        MAX(match_minute) AS latest_late_minute,
        MAX(score_team1) FILTER (
            WHERE reverse_event_order = 1
        ) AS last_event_team1_score,
        MAX(score_team2) FILTER (
            WHERE reverse_event_order = 1
        ) AS last_event_team2_score
    FROM late_events
    GROUP BY match_id
)
SELECT
    m.league_shortcut,
    COUNT(*) AS matches_with_late_events,
    SUM(s.late_goal_events) AS late_goal_events,
    COUNT(*) FILTER (
        WHERE m.home_goals_ft IS NULL
           OR m.away_goals_ft IS NULL
           OR m.is_finished IS DISTINCT FROM TRUE
    ) AS matches_without_verified_ft,
    COUNT(*) FILTER (
        WHERE m.is_finished = TRUE
          AND s.last_event_team1_score = m.home_goals_ft
          AND s.last_event_team2_score = m.away_goals_ft
    ) AS last_event_score_matches_ft,
    COUNT(*) FILTER (
        WHERE m.is_finished = TRUE
          AND s.last_event_team1_score IS NOT NULL
          AND (
              s.last_event_team1_score <> m.home_goals_ft
              OR s.last_event_team2_score <> m.away_goals_ft
          )
    ) AS last_event_score_mismatches,
    COUNT(*) FILTER (
        WHERE s.last_event_team1_score IS NULL
           OR s.last_event_team2_score IS NULL
    ) AS missing_last_event_score
FROM match_event_summary s
JOIN bundesliga.fact_match m
    ON m.match_id = s.match_id
GROUP BY m.league_shortcut
ORDER BY m.league_shortcut;
