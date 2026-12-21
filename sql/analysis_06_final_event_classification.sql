WITH timed AS (
    SELECT
        g.*,
        m.home_goals_ft,
        m.away_goals_ft,
        LAG(g.score_team1) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS prev_home,
        LAG(g.score_team2) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS prev_away,
        COUNT(*) OVER (
            PARTITION BY g.match_id, g.match_minute
        ) AS same_minute_count
    FROM bundesliga.fact_goal g
    JOIN bundesliga.fact_match m ON m.match_id = g.match_id
    WHERE g.match_minute IS NOT NULL
),
match_flags AS (
    SELECT
        match_id,
        BOOL_OR(match_minute IS NULL) AS has_missing_minute
    FROM bundesliga.fact_goal
    GROUP BY match_id
),
classified AS (
    SELECT
        t.*,
        f.has_missing_minute,
        CASE
            WHEN prev_home IS NULL OR prev_away IS NULL THEN 'UNKNOWN'
            WHEN prev_home > prev_away THEN 'HOME_WIN'
            WHEN prev_home < prev_away THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS previous_outcome,
        CASE
            WHEN score_team1 > score_team2 THEN 'HOME_WIN'
            WHEN score_team1 < score_team2 THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS current_outcome,
        CASE
            WHEN prev_home IS NULL OR prev_away IS NULL THEN 'NO_PREVIOUS_SCORE'
            WHEN prev_home = prev_away AND score_team1 > score_team2 THEN 'DRAW_TO_HOME_WIN'
            WHEN prev_home = prev_away AND score_team1 < score_team2 THEN 'DRAW_TO_AWAY_WIN'
            WHEN prev_home > prev_away AND score_team1 = score_team2 THEN 'HOME_LEAD_TO_DRAW'
            WHEN prev_home < prev_away AND score_team1 = score_team2 THEN 'AWAY_LEAD_TO_DRAW'
            WHEN prev_home > prev_away AND score_team1 < score_team2 THEN 'HOME_TO_AWAY_REVERSAL'
            WHEN prev_home < prev_away AND score_team1 > score_team2 THEN 'AWAY_TO_HOME_REVERSAL'
            ELSE 'NO_OUTCOME_CHANGE'
        END AS transition_type,
        CASE
            WHEN same_minute_count > 1 THEN 'SAME_MINUTE'
            WHEN prev_home IS NULL OR prev_away IS NULL THEN 'NO_PREVIOUS_SCORE'
            WHEN score_team1 NOT IN (prev_home, prev_home + 1)
              OR score_team2 NOT IN (prev_away, prev_away + 1)
              OR (score_team1 - prev_home + score_team2 - prev_away) <> 1
                THEN 'NONSTANDARD'
            ELSE 'STANDARD'
        END AS event_quality
    FROM timed t
    JOIN match_flags f ON f.match_id = t.match_id
    WHERE t.match_minute > 85
)
SELECT
    league_shortcut,
    transition_type,
    event_quality,
    has_missing_minute,
    COUNT(*) AS events,
    COUNT(DISTINCT match_id) AS matches
FROM classified
GROUP BY
    league_shortcut, transition_type, event_quality, has_missing_minute
ORDER BY
    league_shortcut, transition_type, event_quality, has_missing_minute;
