SELECT
    goal_id,
    match_id,
    league_shortcut,
    season_start_year,
    match_minute,
    is_overtime,
    score_team1,
    score_team2,
    comment
FROM bundesliga.fact_goal
WHERE match_minute >= 90
   OR is_overtime = TRUE
ORDER BY
    CASE WHEN match_minute = 901 THEN 0 ELSE 1 END,
    match_minute,
    match_id
LIMIT 50;

SELECT
    goal_id,
    match_id,
    league_shortcut,
    season_start_year,
    match_minute,
    is_overtime,
    comment
FROM bundesliga.fact_goal
WHERE match_minute = 901;
