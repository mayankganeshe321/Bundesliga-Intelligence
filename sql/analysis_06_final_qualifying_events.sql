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
flags AS (
    SELECT match_id, BOOL_OR(match_minute IS NULL) AS has_missing_minute
    FROM bundesliga.fact_goal
    GROUP BY match_id
),
qualified AS (
    SELECT
        t.*,
        CASE WHEN prev_home > prev_away THEN 'HOME_WIN'
             WHEN prev_home < prev_away THEN 'AWAY_WIN'
             WHEN prev_home = prev_away THEN 'DRAW' END AS previous_outcome,
        CASE WHEN score_team1 > score_team2 THEN 'HOME_WIN'
             WHEN score_team1 < score_team2 THEN 'AWAY_WIN'
             ELSE 'DRAW' END AS current_outcome,
        CASE WHEN home_goals_ft > away_goals_ft THEN 'HOME_WIN'
             WHEN home_goals_ft < away_goals_ft THEN 'AWAY_WIN'
             ELSE 'DRAW' END AS ft_outcome,
        f.has_missing_minute
    FROM timed t
    JOIN flags f ON f.match_id = t.match_id
    WHERE t.match_minute > 85
)
SELECT
    league_shortcut,
    COUNT(*) AS qualifying_events,
    COUNT(DISTINCT match_id) AS qualifying_matches
FROM qualified
WHERE previous_outcome IS NOT NULL
  AND previous_outcome <> current_outcome
  AND current_outcome = ft_outcome
  AND same_minute_count = 1
  AND has_missing_minute = FALSE
  AND score_team1 IN (prev_home, prev_home + 1)
  AND score_team2 IN (prev_away, prev_away + 1)
  AND score_team1 - prev_home + score_team2 - prev_away = 1
GROUP BY league_shortcut
ORDER BY league_shortcut;
