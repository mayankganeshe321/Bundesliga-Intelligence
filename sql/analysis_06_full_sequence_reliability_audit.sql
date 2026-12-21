WITH timed_events AS (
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
timed_quality AS (
    SELECT
        match_id,
        league_shortcut,
        COUNT(*) FILTER (
            WHERE prev_team1 IS NOT NULL
              AND prev_team2 IS NOT NULL
              AND NOT (
                  (score_team1 = prev_team1 + 1 AND score_team2 = prev_team2)
                  OR
                  (score_team1 = prev_team1 AND score_team2 = prev_team2 + 1)
              )
        ) AS nonstandard_transitions
    FROM timed_events
    GROUP BY match_id, league_shortcut
),
missing_quality AS (
    SELECT
        match_id,
        COUNT(*) AS missing_minute_events
    FROM bundesliga.fact_goal
    WHERE match_minute IS NULL
    GROUP BY match_id
),
same_minute_quality AS (
    SELECT
        match_id,
        COUNT(*) AS same_minute_groups
    FROM (
        SELECT match_id, match_minute
        FROM bundesliga.fact_goal
        WHERE match_minute IS NOT NULL
        GROUP BY match_id, match_minute
        HAVING COUNT(*) > 1
    ) s
    GROUP BY match_id
),
late_matches AS (
    SELECT DISTINCT match_id, league_shortcut
    FROM bundesliga.fact_goal
    WHERE match_minute > 85
)
SELECT
    l.league_shortcut,
    COUNT(*) AS matches_with_late_events,

    COUNT(*) FILTER (
        WHERE COALESCE(m.missing_minute_events, 0) > 0
    ) AS matches_with_missing_minute_goals,

    COUNT(*) FILTER (
        WHERE COALESCE(t.nonstandard_transitions, 0) > 0
    ) AS matches_with_nonstandard_transitions,

    COUNT(*) FILTER (
        WHERE COALESCE(s.same_minute_groups, 0) > 0
    ) AS matches_with_same_minute_goals,

    SUM(COALESCE(m.missing_minute_events, 0))
        AS total_missing_minute_events,

    SUM(COALESCE(t.nonstandard_transitions, 0))
        AS total_nonstandard_transitions

FROM late_matches l
LEFT JOIN missing_quality m ON m.match_id = l.match_id
LEFT JOIN timed_quality t ON t.match_id = l.match_id
LEFT JOIN same_minute_quality s ON s.match_id = l.match_id
GROUP BY l.league_shortcut
ORDER BY l.league_shortcut;
