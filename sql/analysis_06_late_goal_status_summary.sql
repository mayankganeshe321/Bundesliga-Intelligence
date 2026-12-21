WITH timed AS (
    SELECT
        g.*,
        m.home_goals_ft,
        m.away_goals_ft,
        LAG(g.score_team1) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS previous_home_score,
        LAG(g.score_team2) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS previous_away_score,
        COUNT(*) OVER (
            PARTITION BY g.match_id, g.match_minute
        ) AS same_minute_group_size
    FROM bundesliga.fact_goal g
    JOIN bundesliga.fact_match m ON m.match_id = g.match_id
    WHERE g.match_minute IS NOT NULL
),
late AS (
    SELECT *,
        CASE
            WHEN previous_home_score IS NULL OR previous_away_score IS NULL
                THEN 'NO_PREVIOUS_SCORE'
            WHEN same_minute_group_size > 1
                THEN 'SAME_MINUTE_AMBIGUITY'
            WHEN score_team1 NOT IN (previous_home_score, previous_home_score + 1)
              OR score_team2 NOT IN (previous_away_score, previous_away_score + 1)
              OR (score_team1 - previous_home_score
                + score_team2 - previous_away_score) <> 1
                THEN 'NONSTANDARD_TRANSITION'
            WHEN
                CASE WHEN score_team1 > score_team2 THEN 'HOME_WIN'
                     WHEN score_team1 < score_team2 THEN 'AWAY_WIN'
                     ELSE 'DRAW' END
                <>
                CASE WHEN home_goals_ft > away_goals_ft THEN 'HOME_WIN'
                     WHEN home_goals_ft < away_goals_ft THEN 'AWAY_WIN'
                     ELSE 'DRAW' END
                THEN 'LATE_SNAPSHOT_FT_OUTCOME_MISMATCH'
            ELSE 'SEQUENCE_CANDIDATE'
        END AS audit_status
    FROM timed
    WHERE match_minute > 85
)
SELECT
    league_shortcut,
    audit_status,
    COUNT(*) AS late_goal_events,
    COUNT(DISTINCT match_id) AS distinct_matches
FROM late
GROUP BY league_shortcut, audit_status
ORDER BY league_shortcut, audit_status;

SELECT
    league_shortcut,
    COUNT(*) AS total_late_goal_events,
    COUNT(DISTINCT match_id) AS matches_with_late_goals
FROM bundesliga.fact_goal
WHERE match_minute > 85
GROUP BY league_shortcut
ORDER BY league_shortcut;
