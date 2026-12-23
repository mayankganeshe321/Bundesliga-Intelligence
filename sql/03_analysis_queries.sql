-- ============================================================
-- BUNDESLIGA MATCH INTELLIGENCE — COMPLETE 18 ANALYTICAL TASKS
-- Target: PostgreSQL, schema bundesliga
-- All queries read only from the curated warehouse tables/views.
-- ============================================================

-- ------------------------------------------------------------
-- TASK 01: Rebuild the final table of every season from fact_match
--          only (3 pts win, 1 pt draw) and list each champion.
-- ------------------------------------------------------------
WITH team_results AS (
    SELECT league_shortcut, season_start_year, home_team_id AS team_id,
           home_goals_ft AS gf, away_goals_ft AS ga
    FROM bundesliga.fact_match
    WHERE is_finished AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
    UNION ALL
    SELECT league_shortcut, season_start_year, away_team_id AS team_id,
           away_goals_ft AS gf, home_goals_ft AS ga
    FROM bundesliga.fact_match
    WHERE is_finished AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
),
standings AS (
    SELECT league_shortcut, season_start_year, team_id,
           COUNT(*) AS played,
           COUNT(*) FILTER (WHERE gf > ga) AS won,
           COUNT(*) FILTER (WHERE gf = ga) AS drawn,
           COUNT(*) FILTER (WHERE gf < ga) AS lost,
           SUM(gf) AS goals_for, SUM(ga) AS goals_against,
           SUM(gf - ga) AS goal_difference,
           3 * COUNT(*) FILTER (WHERE gf > ga)
             + COUNT(*) FILTER (WHERE gf = ga) AS points
    FROM team_results
    GROUP BY league_shortcut, season_start_year, team_id
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY league_shortcut, season_start_year
               ORDER BY points DESC, goal_difference DESC, goals_for DESC, team_id
           ) AS position
    FROM standings
)
SELECT league_shortcut, season_start_year, position, team_id, played,
       won, drawn, lost, goals_for, goals_against, goal_difference, points
FROM ranked
ORDER BY league_shortcut, season_start_year, position;

-- Champions only
WITH team_results AS (
    SELECT league_shortcut, season_start_year, home_team_id AS team_id,
           home_goals_ft AS gf, away_goals_ft AS ga
    FROM bundesliga.fact_match
    WHERE is_finished AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
    UNION ALL
    SELECT league_shortcut, season_start_year, away_team_id AS team_id,
           away_goals_ft AS gf, home_goals_ft AS ga
    FROM bundesliga.fact_match
    WHERE is_finished AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
),
standings AS (
    SELECT league_shortcut, season_start_year, team_id,
           SUM(gf) AS goals_for, SUM(gf - ga) AS goal_difference,
           3 * COUNT(*) FILTER (WHERE gf > ga)
             + COUNT(*) FILTER (WHERE gf = ga) AS points
    FROM team_results
    GROUP BY league_shortcut, season_start_year, team_id
)
SELECT league_shortcut, season_start_year, team_id, points,
       goal_difference, goals_for
FROM (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY league_shortcut, season_start_year
        ORDER BY points DESC, goal_difference DESC, goals_for DESC, team_id
    ) AS position
    FROM standings
) ranked
WHERE position = 1
ORDER BY league_shortcut, season_start_year;

-- ------------------------------------------------------------
-- TASK 02: Home win %, draw %, away win % per season;
--          which season had the lowest home win rate?
-- ------------------------------------------------------------
SELECT league_shortcut, season_start_year,
       COUNT(*) AS matches,
       ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft > away_goals_ft) / COUNT(*), 2) AS home_win_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft = away_goals_ft) / COUNT(*), 2) AS draw_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft < away_goals_ft) / COUNT(*), 2) AS away_win_pct
FROM bundesliga.fact_match
WHERE is_finished AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
GROUP BY league_shortcut, season_start_year
ORDER BY home_win_pct ASC;

-- Lowest home win rate overall (single answer)
WITH rates AS (
    SELECT league_shortcut, season_start_year,
           COUNT(*) AS matches,
           ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft > away_goals_ft) / COUNT(*), 2) AS home_win_pct
    FROM bundesliga.fact_match
    WHERE is_finished AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
    GROUP BY league_shortcut, season_start_year
)
SELECT * FROM rates ORDER BY home_win_pct ASC LIMIT 1;

-- ------------------------------------------------------------
-- TASK 03: Home win rate in 2020/21 (attendance 0 or NULL)
--          versus seasons before and after; fans vs closed doors.
-- ------------------------------------------------------------
SELECT
    CASE
        WHEN season_start_year = 2020 AND (attendance IS NULL OR attendance = 0) THEN '2020/21 empty or unknown'
        WHEN season_start_year = 2020 AND attendance > 0 THEN '2020/21 with fans'
        WHEN season_start_year BETWEEN 2017 AND 2019 THEN 'Before (2017/18-2019/20)'
        WHEN season_start_year BETWEEN 2021 AND 2023 THEN 'After (2021/22-2023/24)'
        ELSE 'Other'
    END AS cohort,
    COUNT(*) AS matches,
    ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft > away_goals_ft) / COUNT(*), 2) AS home_win_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft = away_goals_ft) / COUNT(*), 2) AS draw_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE home_goals_ft < away_goals_ft) / COUNT(*), 2) AS away_win_pct
FROM bundesliga.fact_match
WHERE league_shortcut = 'bl1' AND is_finished
  AND season_start_year BETWEEN 2017 AND 2023
  AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- ------------------------------------------------------------
-- TASK 04: Goals per match per season; goals by 15-minute bucket.
-- ------------------------------------------------------------
SELECT league_shortcut, season_start_year,
       COUNT(*) AS matches,
       SUM(home_goals_ft + away_goals_ft) AS total_goals,
       ROUND(AVG(home_goals_ft + away_goals_ft)::numeric, 3) AS goals_per_match
FROM bundesliga.fact_match
WHERE is_finished AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;

SELECT CASE
         WHEN minute BETWEEN 0 AND 15 THEN '00-15'
         WHEN minute BETWEEN 16 AND 30 THEN '16-30'
         WHEN minute BETWEEN 31 AND 45 THEN '31-45'
         WHEN minute BETWEEN 46 AND 60 THEN '46-60'
         WHEN minute BETWEEN 61 AND 75 THEN '61-75'
         WHEN minute BETWEEN 76 AND 90 THEN '76-90'
         WHEN minute > 90 THEN '91+'
         ELSE 'Unknown minute'
       END AS minute_bucket,
       COUNT(*) AS goals,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM bundesliga.fact_goal
WHERE minute IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- ------------------------------------------------------------
-- TASK 05: Matches where the team trailing at halftime won;
--          probability of winning when leading at halftime.
-- ------------------------------------------------------------
WITH ht_results AS (
    SELECT match_id, league_shortcut, season_start_year,
           home_team_id AS team_id,
           home_goals_ht AS ht_for, away_goals_ht AS ht_against,
           home_goals_ft AS ft_for, away_goals_ft AS ft_against
    FROM bundesliga.fact_match
    WHERE is_finished AND home_goals_ht IS NOT NULL AND away_goals_ht IS NOT NULL
      AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
    UNION ALL
    SELECT match_id, league_shortcut, season_start_year,
           away_team_id AS team_id,
           away_goals_ht AS ht_for, home_goals_ht AS ht_against,
           away_goals_ft AS ft_for, home_goals_ft AS ft_against
    FROM bundesliga.fact_match
    WHERE is_finished AND home_goals_ht IS NOT NULL AND away_goals_ht IS NOT NULL
      AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
),
labelled AS (
    SELECT *,
           CASE WHEN ht_for > ht_against THEN 'LEADING'
                WHEN ht_for < ht_against THEN 'TRAILING'
                ELSE 'LEVEL' END AS ht_state,
           CASE WHEN ft_for > ft_against THEN 'WIN'
                WHEN ft_for = ft_against THEN 'DRAW'
                ELSE 'LOSS' END AS ft_result
    FROM ht_results
)
SELECT ht_state,
       COUNT(*) AS team_matches,
       COUNT(*) FILTER (WHERE ft_result = 'WIN') AS wins,
       ROUND(100.0 * COUNT(*) FILTER (WHERE ft_result = 'WIN') / COUNT(*), 2) AS win_probability_pct
FROM labelled
GROUP BY ht_state
ORDER BY ht_state;

-- Actual matches (not team-match rows) where a halftime trailer came back to win
SELECT match_id, league_shortcut, season_start_year,
       home_goals_ht AS ht_home, away_goals_ht AS ht_away,
       home_goals_ft AS ft_home, away_goals_ft AS ft_away,
       CASE
         WHEN home_goals_ht < away_goals_ht AND home_goals_ft > away_goals_ft THEN 'HOME'
         WHEN away_goals_ht < home_goals_ht AND away_goals_ft > home_goals_ft THEN 'AWAY'
       END AS comeback_team_role
FROM bundesliga.fact_match
WHERE is_finished AND home_goals_ht IS NOT NULL AND away_goals_ht IS NOT NULL
  AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
  AND ((home_goals_ht < away_goals_ht AND home_goals_ft > away_goals_ft)
    OR (away_goals_ht < home_goals_ht AND away_goals_ft > home_goals_ft))
ORDER BY season_start_year, match_id;

-- ------------------------------------------------------------
-- TASK 06: Biggest comeback (trailing by 2+ goals that won).
--          Uses fact_goal score progression, with halftime fallback.
-- ------------------------------------------------------------
WITH events AS (
    SELECT g.match_id, g.home_team_id, g.away_team_id,
           g.score_home_after, g.score_away_after
    FROM bundesliga.fact_goal g
    UNION ALL
    SELECT f.match_id, f.home_team_id, f.away_team_id,
           f.home_goals_ht, f.away_goals_ht
    FROM bundesliga.fact_match f
    WHERE f.is_finished AND f.home_goals_ht IS NOT NULL AND f.away_goals_ht IS NOT NULL
      AND (f.home_goals_ht <> 0 OR f.away_goals_ht <> 0)
),
team_events AS (
    SELECT match_id, home_team_id AS team_id,
           score_away_after - score_home_after AS deficit
    FROM events
    UNION ALL
    SELECT match_id, away_team_id AS team_id,
           score_home_after - score_away_after AS deficit
    FROM events
),
team_deficit AS (
    SELECT match_id, team_id, MAX(deficit) AS max_deficit
    FROM team_events
    GROUP BY match_id, team_id
)
SELECT f.match_id, f.league_shortcut, f.season_start_year,
       d.team_id AS comeback_team_id, dt.team_name,
       d.max_deficit,
       f.home_goals_ft AS ft_home, f.away_goals_ft AS ft_away
FROM team_deficit d
JOIN bundesliga.fact_match f ON f.match_id = d.match_id
JOIN bundesliga.dim_team dt ON dt.team_id = d.team_id
WHERE d.max_deficit >= 2
  AND ((d.team_id = f.home_team_id AND f.home_goals_ft > f.away_goals_ft)
    OR (d.team_id = f.away_team_id AND f.away_goals_ft > f.home_goals_ft))
ORDER BY d.max_deficit DESC, f.season_start_year, f.match_id
LIMIT 20;

-- ------------------------------------------------------------
-- TASK 07: Late drama — goals after minute 85 that changed the
--          match result (derived from fact_goal score columns).
-- ------------------------------------------------------------
WITH ordered_goals AS (
    SELECT goal_id, match_id, minute, score_home_after, score_away_after,
           LAG(score_home_after, 1, 0) OVER w AS prev_home,
           LAG(score_away_after, 1, 0) OVER w AS prev_away,
           ROW_NUMBER() OVER w AS event_no,
            COUNT(*) OVER (PARTITION BY match_id) AS total_events,
            f.season_start_year, f.home_goals_ft, f.away_goals_ft
    FROM bundesliga.fact_goal g
    JOIN bundesliga.fact_match f USING (match_id)
    WINDOW w AS (PARTITION BY g.match_id ORDER BY g.minute NULLS LAST, g.goal_id)
),
classified AS (
    SELECT *,
           CASE WHEN prev_home > prev_away THEN 'H' WHEN prev_home = prev_away THEN 'D' ELSE 'A' END
             AS result_before,
           CASE WHEN score_home_after > score_away_after THEN 'H'
                WHEN score_home_after = score_away_after THEN 'D' ELSE 'A' END
             AS result_after,
           CASE WHEN home_goals_ft > away_goals_ft THEN 'H'
                WHEN home_goals_ft = away_goals_ft THEN 'D' ELSE 'A' END
             AS final_result
    FROM ordered_goals
)
SELECT goal_id, match_id, minute, prev_home AS score_before_home,
       prev_away AS score_before_away, score_home_after, score_away_after,
       result_before, result_after
FROM classified
WHERE minute > 85
  AND result_before <> result_after
  AND result_after = final_result
ORDER BY season_start_year, match_id, minute;

-- ------------------------------------------------------------
-- TASK 08: Top 10 scorers per season; share of penalties.
-- ------------------------------------------------------------
WITH scorer_season AS (
    SELECT season_start_year, COALESCE(scorer_name, 'Unknown') AS scorer_name,
           COUNT(*) AS goals,
           COUNT(*) FILTER (WHERE is_penalty) AS penalties,
           ROUND(100.0 * COUNT(*) FILTER (WHERE is_penalty) / COUNT(*), 2) AS penalty_share_pct
    FROM bundesliga.fact_goal
    GROUP BY season_start_year, COALESCE(scorer_name, 'Unknown')
),
ranked AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY season_start_year
        ORDER BY goals DESC, penalties ASC, scorer_name
    ) AS scorer_rank
    FROM scorer_season
)
SELECT season_start_year, scorer_rank, scorer_name, goals, penalties, penalty_share_pct
FROM ranked
WHERE scorer_rank <= 10
ORDER BY season_start_year, scorer_rank;

-- ------------------------------------------------------------
-- TASK 09: Average attendance per stadium; correlation between
--          attendance and home points.
-- ------------------------------------------------------------
SELECT v.venue_id, v.stadium, v.city,
       COUNT(*) AS matches,
       COUNT(f.attendance) AS matches_with_attendance,
       ROUND(AVG(f.attendance)) AS avg_attendance,
       ROUND(AVG(f.attendance) FILTER (WHERE f.attendance > 0)) AS avg_attendance_nonzero
FROM bundesliga.fact_match f
JOIN bundesliga.dim_venue v USING (venue_id)
GROUP BY v.venue_id, v.stadium, v.city
ORDER BY avg_attendance DESC NULLS LAST;

WITH home_points AS (
    SELECT league_shortcut, season_start_year, kickoff_utc, attendance,
           CASE WHEN home_goals_ft > away_goals_ft THEN 3
                WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END AS home_points
    FROM bundesliga.fact_match
    WHERE is_finished AND attendance IS NOT NULL AND attendance > 0
      AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
)
SELECT league_shortcut, season_start_year,
       COUNT(*) AS matches,
       ROUND(CORR(attendance, home_points)::numeric, 4) AS attendance_home_points_corr
FROM home_points
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;

SELECT COUNT(*) AS matches,
       ROUND(CORR(attendance,
                  CASE WHEN home_goals_ft > away_goals_ft THEN 3
                       WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END)::numeric, 4)
         AS overall_attendance_home_points_corr
FROM bundesliga.fact_match
WHERE is_finished AND attendance > 0
  AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL;

-- ------------------------------------------------------------
-- TASK 10: The matchday with the most goals in history.
-- ------------------------------------------------------------
SELECT league_shortcut, season_start_year, matchday,
       COUNT(*) AS matches,
       SUM(home_goals_ft + away_goals_ft) AS total_goals,
       ROUND(AVG(home_goals_ft + away_goals_ft)::numeric, 2) AS goals_per_match
FROM bundesliga.fact_match
WHERE is_finished AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
GROUP BY league_shortcut, season_start_year, matchday
ORDER BY total_goals DESC, league_shortcut, season_start_year, matchday
LIMIT 10;

-- ------------------------------------------------------------
-- TASK 11: Every team-season where points_diff <> 0,
--          with an automated diagnostic reason.
-- ------------------------------------------------------------
WITH played AS (
    SELECT league_shortcut, season_start_year, home_team_id AS team_id, 1 AS finished_match
    FROM bundesliga.fact_match WHERE is_finished
    UNION ALL
    SELECT league_shortcut, season_start_year, away_team_id AS team_id, 1
    FROM bundesliga.fact_match WHERE is_finished
),
coverage AS (
    SELECT league_shortcut, season_start_year, team_id,
           COUNT(*) AS matches_played
    FROM played
    GROUP BY league_shortcut, season_start_year, team_id
)
SELECT tv.league_shortcut, tv.season_start_year, tv.team_id,
       dt.team_name,
       tv.official_points, tv.computed_points, tv.points_diff,
       c.matches_played,
        CASE
          WHEN tv.official_points IS NULL
            THEN 'Official table API returned no standings for this season'
          WHEN tv.computed_points > tv.official_points
            THEN 'Points deduction / sanction in official table'
          WHEN c.matches_played < 34
            THEN 'Missing or unloaded matches'
          WHEN tv.computed_points < tv.official_points
            THEN 'Official award or unrecorded match result'
          ELSE 'Data discrepancy'
        END AS likely_reason
FROM bundesliga.table_validation tv
LEFT JOIN coverage c USING (league_shortcut, season_start_year, team_id)
JOIN bundesliga.dim_team dt USING (team_id)
WHERE tv.points_diff <> 0 OR tv.official_points IS NULL
ORDER BY tv.points_diff, tv.league_shortcut, tv.season_start_year, tv.team_id;

-- ------------------------------------------------------------
-- TASK 12: fact_goal row count vs home_goals_ft + away_goals_ft.
--          Report percentage of mismatched matches.
-- ------------------------------------------------------------
WITH reconciliation AS (
    SELECT f.match_id, f.league_shortcut, f.season_start_year,
           f.home_goals_ft + f.away_goals_ft AS score_goals,
           COUNT(g.goal_id) AS goal_rows,
           MAX(g.goal_id) AS last_goal_id
    FROM bundesliga.fact_match f
    LEFT JOIN bundesliga.fact_goal g USING (match_id)
    WHERE f.is_finished AND f.home_goals_ft IS NOT NULL AND f.away_goals_ft IS NOT NULL
    GROUP BY f.match_id, f.league_shortcut, f.season_start_year,
             f.home_goals_ft, f.away_goals_ft
)
SELECT COUNT(*) AS finished_matches,
       COUNT(*) FILTER (WHERE goal_rows <> score_goals) AS mismatched_matches,
       ROUND(100.0 * COUNT(*) FILTER (WHERE goal_rows <> score_goals) / COUNT(*), 2) AS mismatch_pct,
       COUNT(*) FILTER (WHERE goal_rows < score_goals) AS missing_goal_events,
       COUNT(*) FILTER (WHERE goal_rows > score_goals) AS extra_goal_events
FROM reconciliation;

-- ------------------------------------------------------------
-- TASK 13: Longest unbeaten streak per team across seasons
--          (gaps and islands on fact_team_match, 2 rows per match).
-- ------------------------------------------------------------
WITH ordered_matches AS (
    SELECT team_id, match_id, kickoff_utc,
           result,
           SUM(CASE WHEN result = 'LOSS' THEN 1 ELSE 0 END) OVER (
               PARTITION BY team_id
               ORDER BY kickoff_utc, match_id
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS loss_group
    FROM bundesliga.fact_team_match
    WHERE result IN ('WIN', 'DRAW', 'LOSS')
),
streaks AS (
    SELECT team_id, loss_group, COUNT(*) AS streak_length,
           MIN(kickoff_utc) AS streak_start, MAX(kickoff_utc) AS streak_end
    FROM ordered_matches
    WHERE result IN ('WIN', 'DRAW')
    GROUP BY team_id, loss_group
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY team_id
               ORDER BY streak_length DESC, streak_start
           ) AS streak_rank
    FROM streaks
)
SELECT r.team_id, dt.team_name, r.streak_length AS longest_unbeaten_streak,
       r.streak_start, r.streak_end
FROM ranked r
JOIN bundesliga.dim_team dt USING (team_id)
WHERE r.streak_rank = 1
ORDER BY r.streak_length DESC, dt.team_name
LIMIT 20;

-- ------------------------------------------------------------
-- TASK 14: Rolling form — points in the last 5 matches per team
--          (window frame). Also used for EXPLAIN ANALYZE in Task 18.
-- ------------------------------------------------------------
SELECT team_id, match_id, league_shortcut, season_start_year, matchday,
       kickoff_utc, result, points,
       SUM(points) OVER (
           PARTITION BY team_id
           ORDER BY kickoff_utc, match_id
           ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
       ) AS points_last_5,
       COUNT(*) OVER (
           PARTITION BY team_id
           ORDER BY kickoff_utc, match_id
           ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
       ) AS matches_in_window
FROM bundesliga.fact_team_match
WHERE result <> 'UNKNOWN'
ORDER BY team_id, kickoff_utc, match_id;

-- ------------------------------------------------------------
-- TASK 15: Promoted teams from bl2 — first-season bl1 points
--          compared with their Elo before promotion.
-- ------------------------------------------------------------
WITH bl1_first_season AS (
    SELECT DISTINCT ON (team_id)
           team_id, season_start_year, points
    FROM bundesliga.mart_standings
    WHERE league_shortcut = 'bl1' AND played > 0
    ORDER BY team_id, season_start_year
)
SELECT b1.team_id, dt.team_name, b1.season_start_year AS first_bl1_season,
       b1.points AS first_bl1_points,
       ROUND(b2.rating_after, 1) AS elo_before_promotion,
       ROUND(b1.points - AVG(b1.points) OVER (), 1) AS points_vs_promoted_avg
FROM bl1_first_season b1
JOIN LATERAL (
    SELECT e.rating_after
    FROM bundesliga.fact_match f
    JOIN bundesliga.elo_rating e
      ON e.match_id = f.match_id AND e.team_id = b1.team_id
    WHERE f.league_shortcut = 'bl2'
      AND f.season_start_year = b1.season_start_year - 1
      AND f.is_finished
    ORDER BY f.kickoff_utc DESC, f.match_id DESC
    LIMIT 1
) b2 ON TRUE
JOIN bundesliga.dim_team dt ON dt.team_id = b1.team_id
ORDER BY b1.season_start_year, b1.points DESC;

-- ------------------------------------------------------------
-- TASK 16: Top 10 highest Elo ratings ever reached, with date.
-- ------------------------------------------------------------
SELECT e.team_id, dt.team_name,
       ROUND(e.rating_after, 2) AS peak_elo,
       f.kickoff_utc::date AS achieved_date,
       f.league_shortcut, f.season_start_year, f.match_id
FROM bundesliga.elo_rating e
JOIN bundesliga.fact_match f USING (match_id)
JOIN bundesliga.dim_team dt USING (team_id)
ORDER BY e.rating_after DESC, f.kickoff_utc
LIMIT 10;

-- ------------------------------------------------------------
-- TASK 17: Test seasons (2019-2025) — share of matches where the
--          Elo favourite won.
-- ------------------------------------------------------------
WITH match_elo AS (
    SELECT f.match_id, f.season_start_year, f.league_shortcut,
           f.home_goals_ft, f.away_goals_ft,
           eh.rating_before AS home_elo, ea.rating_before AS away_elo,
           (eh.rating_before + mp_home.param_value - ea.rating_before) AS adjusted_diff
    FROM bundesliga.fact_match f
    JOIN bundesliga.elo_rating eh
      ON eh.match_id = f.match_id AND eh.team_id = f.home_team_id
    JOIN bundesliga.elo_rating ea
      ON ea.match_id = f.match_id AND ea.team_id = f.away_team_id
    CROSS JOIN (SELECT param_value FROM bundesliga.model_params
                WHERE param_key = 'home_advantage') mp_home
    WHERE f.is_finished AND f.season_start_year BETWEEN 2019 AND 2025
      AND f.home_goals_ft IS NOT NULL AND f.away_goals_ft IS NOT NULL
),
labelled AS (
    SELECT *,
           CASE WHEN adjusted_diff >= 0 THEN 'HOME' ELSE 'AWAY' END AS favourite,
           CASE WHEN home_goals_ft > away_goals_ft THEN 'HOME'
                WHEN home_goals_ft < away_goals_ft THEN 'AWAY'
                ELSE 'DRAW' END AS winner
    FROM match_elo
)
SELECT season_start_year,
       COUNT(*) AS matches,
       COUNT(*) FILTER (WHERE favourite = winner) AS favourite_wins,
       ROUND(100.0 * COUNT(*) FILTER (WHERE favourite = winner) / COUNT(*), 2) AS favourite_win_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE winner = 'DRAW') / COUNT(*), 2) AS draw_pct
FROM labelled
GROUP BY season_start_year
ORDER BY season_start_year;

-- Overall test-season share
WITH match_elo AS (
    SELECT f.match_id,
           f.home_goals_ft, f.away_goals_ft,
           (eh.rating_before + mp.param_value - ea.rating_before) AS adjusted_diff
    FROM bundesliga.fact_match f
    JOIN bundesliga.elo_rating eh
      ON eh.match_id = f.match_id AND eh.team_id = f.home_team_id
    JOIN bundesliga.elo_rating ea
      ON ea.match_id = f.match_id AND ea.team_id = f.away_team_id
    CROSS JOIN (SELECT param_value FROM bundesliga.model_params
                WHERE param_key = 'home_advantage') mp
    WHERE f.is_finished AND f.season_start_year BETWEEN 2019 AND 2025
      AND f.home_goals_ft IS NOT NULL AND f.away_goals_ft IS NOT NULL
)
SELECT COUNT(*) AS test_matches,
       COUNT(*) FILTER (
         WHERE (adjusted_diff >= 0 AND home_goals_ft > away_goals_ft)
            OR (adjusted_diff < 0 AND away_goals_ft > home_goals_ft)
       ) AS favourite_wins,
       ROUND(100.0 * COUNT(*) FILTER (
         WHERE (adjusted_diff >= 0 AND home_goals_ft > away_goals_ft)
            OR (adjusted_diff < 0 AND away_goals_ft > home_goals_ft)
       ) / COUNT(*), 2) AS favourite_win_pct
FROM match_elo;

-- ------------------------------------------------------------
-- TASK 18: EXPLAIN ANALYZE on Task 14 before and after indexing.
--          The covering indexes are created in 02_indexes.sql.
--          Record the actual timings in docs/INSIGHTS_REPORT.md.
-- ------------------------------------------------------------
-- Before index: run this section on a fresh schema before applying 02_indexes.sql.
EXPLAIN (ANALYZE, BUFFERS)
SELECT team_id, match_id, kickoff_utc, points,
       SUM(points) OVER (
           PARTITION BY team_id
           ORDER BY kickoff_utc, match_id
           ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
       ) AS points_last_5
FROM bundesliga.fact_team_match
WHERE result <> 'UNKNOWN'
ORDER BY team_id, kickoff_utc, match_id;

-- After index:
CREATE INDEX IF NOT EXISTS idx_match_home_kickoff_cover
    ON bundesliga.fact_match (home_team_id, kickoff_utc, match_id)
    INCLUDE (home_goals_ft, away_goals_ft);
CREATE INDEX IF NOT EXISTS idx_match_away_kickoff_cover
    ON bundesliga.fact_match (away_team_id, kickoff_utc, match_id)
    INCLUDE (home_goals_ft, away_goals_ft);
ANALYZE bundesliga.fact_match;

EXPLAIN (ANALYZE, BUFFERS)
SELECT team_id, match_id, kickoff_utc, points,
       SUM(points) OVER (
           PARTITION BY team_id
           ORDER BY kickoff_utc, match_id
           ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
       ) AS points_last_5
FROM bundesliga.fact_team_match
WHERE result <> 'UNKNOWN'
ORDER BY team_id, kickoff_utc, match_id;
