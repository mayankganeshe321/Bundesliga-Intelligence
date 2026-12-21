WITH ordered_events AS (
    SELECT
        g.*,
        LAG(g.score_team1) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS previous_team1_score,
        LAG(g.score_team2) OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute, g.goal_id
        ) AS previous_team2_score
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
)
SELECT
    l.league_shortcut,
    l.match_id,
    l.match_minute,
    l.match_home_team_id AS home_team_id,
    l.match_away_team_id AS away_team_id,
    l.previous_team1_score,
    l.previous_team2_score,
    l.score_team1,
    l.score_team2,
    l.home_goals_ft,
    l.away_goals_ft,
    CASE
        WHEN l.previous_team1_score IS NULL
          OR l.previous_team2_score IS NULL THEN 'UNKNOWN'
        WHEN l.previous_team1_score > l.previous_team2_score THEN 'HOME_WIN'
        WHEN l.previous_team1_score < l.previous_team2_score THEN 'AWAY_WIN'
        ELSE 'DRAW'
    END AS previous_outcome,
    CASE
        WHEN l.score_team1 > l.score_team2 THEN 'HOME_WIN'
        WHEN l.score_team1 < l.score_team2 THEN 'AWAY_WIN'
        ELSE 'DRAW'
    END AS last_event_outcome,
    CASE
        WHEN l.home_goals_ft > l.away_goals_ft THEN 'HOME_WIN'
        WHEN l.home_goals_ft < l.away_goals_ft THEN 'AWAY_WIN'
        ELSE 'DRAW'
    END AS actual_ft_outcome,
    l.scoring_team_id,
    l.goal_getter_name,
    l.is_own_goal,
    l.is_overtime
FROM last_late l
WHERE l.score_team1 IS DISTINCT FROM l.home_goals_ft
   OR l.score_team2 IS DISTINCT FROM l.away_goals_ft
   OR (
        CASE
            WHEN l.score_team1 > l.score_team2 THEN 'HOME_WIN'
            WHEN l.score_team1 < l.score_team2 THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END
      ) <> (
        CASE
            WHEN l.home_goals_ft > l.away_goals_ft THEN 'HOME_WIN'
            WHEN l.home_goals_ft < l.away_goals_ft THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END
      )
ORDER BY l.league_shortcut, l.match_id;
