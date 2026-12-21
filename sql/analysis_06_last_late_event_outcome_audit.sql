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
late_events AS (
    SELECT
        g.*,
        m.home_goals_ft,
        m.away_goals_ft,
        ROW_NUMBER() OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute DESC, g.goal_id DESC
        ) AS late_event_rank
    FROM ordered_events g
    JOIN bundesliga.fact_match m
        ON m.match_id = g.match_id
    WHERE g.match_minute > 85
),
last_late AS (
    SELECT *
    FROM late_events
    WHERE late_event_rank = 1
),
outcomes AS (
    SELECT
        *,
        CASE
            WHEN previous_team1_score IS NULL
              OR previous_team2_score IS NULL THEN 'UNKNOWN'
            WHEN previous_team1_score > previous_team2_score THEN 'HOME_WIN'
            WHEN previous_team1_score < previous_team2_score THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS previous_outcome,

        CASE
            WHEN score_team1 > score_team2 THEN 'HOME_WIN'
            WHEN score_team1 < score_team2 THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS last_event_outcome,

        CASE
            WHEN home_goals_ft > away_goals_ft THEN 'HOME_WIN'
            WHEN home_goals_ft < away_goals_ft THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS actual_ft_outcome
    FROM last_late
)
SELECT
    league_shortcut,
    COUNT(*) AS matches_with_late_events,

    COUNT(*) FILTER (
        WHERE score_team1 = home_goals_ft
          AND score_team2 = away_goals_ft
    ) AS last_snapshot_matches_ft,

    COUNT(*) FILTER (
        WHERE last_event_outcome = actual_ft_outcome
    ) AS last_event_outcome_matches_ft,

    COUNT(*) FILTER (
        WHERE previous_outcome <> 'UNKNOWN'
          AND previous_outcome <> last_event_outcome
    ) AS last_late_goal_changed_outcome,

    COUNT(*) FILTER (
        WHERE previous_outcome <> 'UNKNOWN'
          AND previous_outcome <> last_event_outcome
          AND last_event_outcome = actual_ft_outcome
    ) AS changed_outcome_and_matches_ft

FROM outcomes
GROUP BY league_shortcut
ORDER BY league_shortcut;
