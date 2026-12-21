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
        ROW_NUMBER() OVER (
            PARTITION BY g.match_id
            ORDER BY g.match_minute DESC, g.goal_id DESC
        ) AS rn
    FROM ordered_events g
    JOIN bundesliga.fact_match m
        ON m.match_id = g.match_id
    WHERE g.match_minute > 85
),
candidates AS (
    SELECT
        *,
        CASE
            WHEN prev_team1 IS NULL OR prev_team2 IS NULL THEN 'UNKNOWN'
            WHEN prev_team1 > prev_team2 THEN 'HOME_WIN'
            WHEN prev_team1 < prev_team2 THEN 'AWAY_WIN'
            ELSE 'DRAW'
        END AS previous_outcome,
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
    FROM ranked_late
    WHERE rn = 1
),
candidate_matches AS (
    SELECT *
    FROM candidates
    WHERE prev_team1 IS NOT NULL
      AND prev_team2 IS NOT NULL
      AND (
          CASE
              WHEN prev_team1 > prev_team2 THEN 'HOME_WIN'
              WHEN prev_team1 < prev_team2 THEN 'AWAY_WIN'
              ELSE 'DRAW'
          END
      ) <> (
          CASE
              WHEN score_team1 > score_team2 THEN 'HOME_WIN'
              WHEN score_team1 < score_team2 THEN 'AWAY_WIN'
              ELSE 'DRAW'
          END
      )
      AND (
          CASE
              WHEN score_team1 > score_team2 THEN 'HOME_WIN'
              WHEN score_team1 < score_team2 THEN 'AWAY_WIN'
              ELSE 'DRAW'
          END
      ) = (
          CASE
              WHEN home_goals_ft > away_goals_ft THEN 'HOME_WIN'
              WHEN home_goals_ft < away_goals_ft THEN 'AWAY_WIN'
              ELSE 'DRAW'
          END
      )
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
)
SELECT
    c.league_shortcut,
    COUNT(*) AS candidate_matches,

    COUNT(*) FILTER (
        WHERE COALESCE(m.missing_events, 0) > 0
    ) AS with_missing_minute_events,

    COUNT(*) FILTER (
        WHERE COALESCE(t.nonstandard_transitions, 0) > 0
    ) AS with_nonstandard_transitions,

    COUNT(*) FILTER (
        WHERE COALESCE(s.same_minute_groups, 0) > 0
    ) AS with_same_minute_groups,

    COUNT(*) FILTER (
        WHERE COALESCE(m.missing_events, 0) = 0
          AND COALESCE(t.nonstandard_transitions, 0) = 0
          AND COALESCE(s.same_minute_groups, 0) = 0
    ) AS clean_sequence_candidates

FROM candidate_matches c
LEFT JOIN missing_quality m ON m.match_id = c.match_id
LEFT JOIN transition_quality t ON t.match_id = c.match_id
LEFT JOIN same_minute_quality s ON s.match_id = c.match_id
GROUP BY c.league_shortcut
ORDER BY c.league_shortcut;
