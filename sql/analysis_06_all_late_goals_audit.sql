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
    JOIN bundesliga.fact_match m
      ON m.match_id = g.match_id
    WHERE g.match_minute IS NOT NULL
),
late AS (
    SELECT *,
        CASE
            WHEN score_team1 > score_team2 THEN 'HOME_WIN'
            WHEN score_team1 < score_team2 THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS late_outcome,
        CASE
            WHEN home_goals_ft > away_goals_ft THEN 'HOME_WIN'
            WHEN home_goals_ft < away_goals_ft THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS ft_outcome
    FROM timed
    WHERE match_minute > 85
)
SELECT
    league_shortcut,
    season_start_year,
    match_id,
    goal_id,
    match_minute,
    goal_getter_name,
    previous_home_score,
    previous_away_score,
    score_team1 AS late_home_score,
    score_team2 AS late_away_score,
    late_outcome,
    ft_outcome,
    home_goals_ft,
    away_goals_ft,
    same_minute_group_size,
    is_own_goal,
    is_overtime,
    CASE
        WHEN previous_home_score IS NULL
          OR previous_away_score IS NULL THEN 'NO_PREVIOUS_SCORE'
        WHEN same_minute_group_size > 1 THEN 'SAME_MINUTE_AMBIGUITY'
        WHEN score_team1 NOT IN (previous_home_score, previous_home_score + 1)
          OR score_team2 NOT IN (previous_away_score, previous_away_score + 1)
          OR (
              score_team1 - previous_home_score
              + score_team2 - previous_away_score
          ) <> 1 THEN 'NONSTANDARD_TRANSITION'
        WHEN late_outcome <> ft_outcome THEN 'LATE_SNAPSHOT_FT_OUTCOME_MISMATCH'
        ELSE 'SEQUENCE_CANDIDATE'
    END AS audit_status
FROM late
ORDER BY league_shortcut, match_id, match_minute, goal_id;
