SELECT
    g.league_shortcut,
    g.season_start_year,
    g.match_id,
    m.home_team_id,
    m.away_team_id,
    m.home_goals_ft,
    m.away_goals_ft,
    g.goal_id,
    g.match_minute,
    g.goal_getter_name,
    g.scoring_team_id,
    g.score_team1,
    g.score_team2,
    g.is_own_goal,
    g.is_overtime,
    CASE
        WHEN g.match_minute IS NULL THEN 'MISSING_MINUTE'
        WHEN g.match_minute > 85 THEN 'LATE_EVENT'
        ELSE 'EARLIER_EVENT'
    END AS event_period
FROM bundesliga.fact_goal g
JOIN bundesliga.fact_match m
    ON m.match_id = g.match_id
WHERE g.match_id IN (
    23954, 27795, 39817, 39912, 39952,
    45565, 45587, 51389, 55349, 55362,
    55474, 64107, 66880, 66924, 77263,
    77279, 77340, 77541,
    19469, 24068, 45806, 45849, 45854,
    51544, 55681, 55722, 63599, 63673,
    63686, 63749, 63847, 66954, 78055
)
ORDER BY
    g.league_shortcut,
    g.match_id,
    g.match_minute NULLS FIRST,
    g.goal_id;
