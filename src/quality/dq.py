"""Persist CSV and SQL data-quality rules to bundesliga.dq_results."""

from datetime import datetime, timezone

from src.quality.data_quality import run_data_quality
from src.quality.validate_raw import validate_raw_files


SQL_RULES = [
    (
        "sql_complete_season_306_matches", "fact_match", "ERROR",
        """SELECT COUNT(*) FROM (
             SELECT league_shortcut, season_start_year
             FROM bundesliga.fact_match
             GROUP BY 1, 2
             HAVING COUNT(*) <> 306
                OR COUNT(*) FILTER (WHERE is_finished) <> 306
           ) t""",
    ),
    (
        "sql_team_plays_34_matches_per_season", "fact_match", "ERROR",
        """SELECT COUNT(*) FROM (
             SELECT league_shortcut, season_start_year, team_id
             FROM bundesliga.fact_team_match
             GROUP BY 1, 2, 3
             HAVING COUNT(*) <> 34
           ) t""",
    ),
    (
        "sql_home_away_distinct", "fact_match", "ERROR",
        "SELECT COUNT(*) FROM bundesliga.fact_match WHERE home_team_id = away_team_id",
    ),
    (
        "sql_no_negative_scores", "fact_match", "ERROR",
        """SELECT COUNT(*) FROM bundesliga.fact_match
           WHERE LEAST(
               COALESCE(home_goals_ht, 0), COALESCE(away_goals_ht, 0),
               COALESCE(home_goals_ft, 0), COALESCE(away_goals_ft, 0)
           ) < 0""",
    ),
    (
        "sql_kickoff_inside_season_window", "fact_match", "ERROR",
        """SELECT COUNT(*) FROM bundesliga.fact_match
           WHERE kickoff_utc < make_timestamptz(season_start_year, 7, 1, 0, 0, 0, 'UTC')
              OR kickoff_utc >= make_timestamptz(season_start_year + 1, 7, 1, 0, 0, 0, 'UTC')""",
    ),
    (
        "sql_goal_match_fk_valid", "fact_goal", "ERROR",
        """SELECT COUNT(*) FROM bundesliga.fact_goal g
           LEFT JOIN bundesliga.fact_match m USING (match_id)
           WHERE m.match_id IS NULL""",
    ),
    (
        "sql_goal_nonnegative_minute", "fact_goal", "ERROR",
        "SELECT COUNT(*) FROM bundesliga.fact_goal WHERE minute < 0",
    ),
    (
        "sql_table_validation_coverage", "table_validation", "ERROR",
        "SELECT COUNT(*) FROM (SELECT COUNT(*) FROM bundesliga.table_validation HAVING COUNT(*) <> 576) t",
    ),
    (
        "sql_points_diff_exceptions_documented", "table_validation", "WARN",
        "SELECT COUNT(*) FROM bundesliga.table_validation WHERE points_diff <> 0",
    ),
    (
        "sql_official_table_unavailable", "table_validation", "WARN",
        "SELECT COUNT(*) FROM bundesliga.table_validation WHERE official_points IS NULL",
    ),
    (
        "sql_elo_not_null_and_in_range", "elo_rating", "ERROR",
        """SELECT COUNT(*) FROM bundesliga.elo_rating
           WHERE rating_before IS NULL OR rating_after IS NULL
              OR rating_before NOT BETWEEN 1000 AND 2200
              OR rating_after NOT BETWEEN 1000 AND 2200
              OR k_factor IS NULL""",
    ),
    (
        "sql_elo_covers_all_finished_matches", "elo_rating", "ERROR",
        """SELECT COUNT(*) FROM (
             SELECT match_id FROM bundesliga.fact_match WHERE is_finished
             EXCEPT SELECT match_id FROM bundesliga.elo_rating
           ) t""",
    ),
    (
        "sql_sim_title_probabilities_sum_to_one", "sim_results", "ERROR",
        """SELECT COUNT(*) FROM (
             SELECT league_shortcut, season_start_year, as_of_matchday
             FROM bundesliga.sim_results
             GROUP BY 1, 2, 3
             HAVING ABS(SUM(p_title) - 1.0) > 0.001
           ) t""",
    ),
    (
        "sql_sim_relegation_mass_three", "sim_results", "ERROR",
        """SELECT COUNT(*) FROM (
             SELECT league_shortcut, season_start_year, as_of_matchday
             FROM bundesliga.sim_results
             GROUP BY 1, 2, 3
             HAVING ABS(SUM(p_relegation) - 3.0) > 0.001
           ) t""",
    ),
    (
        "sql_backtest_probabilities_sum_to_one", "backtest_predictions", "ERROR",
        """SELECT COUNT(*) FROM bundesliga.backtest_predictions
           WHERE ABS(elo_home_probability + elo_draw_probability
                     + elo_away_probability - 1.0) > 0.001""",
    ),
    (
        "sql_validation_reconciles_with_matches", "table_validation", "ERROR",
        """WITH rebuilt AS (
             SELECT league_shortcut, season_start_year, team_id,
                    3 * COUNT(*) FILTER (WHERE goals_scored > goals_conceded)
                    + COUNT(*) FILTER (WHERE goals_scored = goals_conceded) AS pts
             FROM bundesliga.fact_team_match
             WHERE result <> 'UNKNOWN'
             GROUP BY 1, 2, 3
           )
           SELECT COUNT(*) FROM bundesliga.table_validation v
           JOIN rebuilt r USING (league_shortcut, season_start_year, team_id)
           WHERE v.computed_points <> r.pts""",
    ),
]


def _persist(cur, run_id, rule_name, table_name, severity, failed_rows, checked_at):
    mapped_severity = "WARN" if severity.upper() in ("WARNING", "WARN") else "ERROR"
    cur.execute(
        """INSERT INTO bundesliga.dq_results
           (run_id, rule_name, table_name, severity, passed, failed_rows, checked_at)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (run_id, rule_name, table_name, mapped_severity,
         failed_rows == 0, int(failed_rows), checked_at),
    )


def run_quality_checks(conn, run_id, data_dir=None, report_dir=None, raw_dir=None):
    """Run raw, CSV and SQL rules; persist every result to dq_results.

    Returns (error_failures, warning_failures, total_checks).
    """
    checked_at = datetime.now(timezone.utc)
    csv_result = run_data_quality(data_dir=data_dir, report_dir=report_dir)

    with conn.cursor() as cur:
        for rule in csv_result["results"]:
            _persist(
                cur, run_id, rule["check_name"], rule["table_name"],
                rule["severity"], rule["issue_count"], checked_at,
            )
        if raw_dir is not None:
            raw_results = validate_raw_files(raw_dir=raw_dir)
            incomplete = [
                r for r in raw_results
                if r["status"] != "PASS"
            ]
            _persist(
                cur, run_id, "raw_complete_season_306_finished", "data/raw",
                "ERROR", len(incomplete), checked_at,
            )

        for rule_name, table_name, severity, sql in SQL_RULES:
            cur.execute(sql)
            failed_rows = int(cur.fetchone()[0])
            _persist(
                cur, run_id, rule_name, table_name, severity,
                failed_rows, checked_at,
            )

    conn.commit()

    with conn.cursor() as cur:
        cur.execute(
            """SELECT COUNT(*) FROM bundesliga.dq_results
               WHERE run_id = %s AND severity = 'ERROR' AND NOT passed""",
            (run_id,),
        )
        error_failures = int(cur.fetchone()[0])
        cur.execute(
            """SELECT COUNT(*) FROM bundesliga.dq_results
               WHERE run_id = %s AND severity = 'WARN' AND NOT passed""",
            (run_id,),
        )
        warning_failures = int(cur.fetchone()[0])
        cur.execute(
            "SELECT COUNT(*) FROM bundesliga.dq_results WHERE run_id = %s",
            (run_id,),
        )
        total_checks = int(cur.fetchone()[0])

    return error_failures, warning_failures, total_checks
