"""Idempotent PostgreSQL warehouse loads, run logging and mart refresh."""

from datetime import datetime, timezone

import pandas as pd
from psycopg2 import sql
from psycopg2.extras import execute_values

from src.db import PROJECT_ROOT, SCHEMA, connect
from src.load.load_postgres import clean_dataframe


def init_schema(conn):
    """Apply the canonical schema and all indexes."""
    with conn.cursor() as cur:
        cur.execute(
            (PROJECT_ROOT / "sql" / "01_schema.sql").read_text(encoding="utf-8-sig")
        )
        cur.execute(
            (PROJECT_ROOT / "sql" / "02_indexes.sql").read_text(encoding="utf-8-sig")
        )
    conn.commit()


def start_run(conn, pipeline_step, rows_extracted=None, watermark=None):
    """Insert a RUNNING entry into etl_run_log and return its run_id."""
    with conn.cursor() as cur:
        cur.execute(
            f"""INSERT INTO {SCHEMA}.etl_run_log
                (pipeline_step, started_at, status, rows_extracted, watermark)
                VALUES (%s, %s, 'RUNNING', %s, %s)
                RETURNING run_id""",
            (pipeline_step, datetime.now(timezone.utc), rows_extracted, watermark),
        )
        run_id = cur.fetchone()[0]
    conn.commit()
    return run_id


def finish_run(conn, run_id, status, rows_loaded=None, error_message=None,
               watermark=None, rows_extracted=None):
    """Close an etl_run_log entry with its final status."""
    with conn.cursor() as cur:
        cur.execute(
            f"""UPDATE {SCHEMA}.etl_run_log
                SET status = %s,
                    finished_at = %s,
                    rows_extracted = COALESCE(%s, rows_extracted),
                    rows_loaded = COALESCE(%s, rows_loaded),
                    watermark = COALESCE(%s, watermark),
                    error_message = %s
                WHERE run_id = %s""",
            (status, datetime.now(timezone.utc), rows_extracted, rows_loaded,
             watermark, error_message, run_id),
        )
    conn.commit()


def get_watermark(conn):
    """Return the last loaded match lastUpdateDateTime as an ISO string."""
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT MAX(last_update_utc) FROM {SCHEMA}.fact_match"
        )
        value = cur.fetchone()[0]
    return value.isoformat() if value is not None else None


def upsert_dataframe(cur, table, df, key_cols):
    """Upsert a DataFrame into a warehouse table using ON CONFLICT."""
    if isinstance(key_cols, str):
        key_cols = [key_cols]
    columns = list(df.columns)
    records = clean_dataframe(df)
    if not records:
        return 0

    missing = [col for col in key_cols if col not in columns]
    if missing:
        raise ValueError(f"{table}: missing key column(s) {missing}")

    update_cols = [c for c in columns if c not in key_cols]
    conflict_action = (
        sql.SQL("DO UPDATE SET {}").format(
            sql.SQL(", ").join(
                sql.SQL("{} = EXCLUDED.{}").format(
                    sql.Identifier(c), sql.Identifier(c)
                )
                for c in update_cols
            )
        ) if update_cols else sql.SQL("DO NOTHING")
    )
    query = sql.SQL("""
        INSERT INTO {}.{} ({})
        VALUES %s
        ON CONFLICT ({}) {}
    """).format(
        sql.Identifier(SCHEMA),
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join(map(sql.Identifier, key_cols)),
        conflict_action,
    )
    execute_values(cur, query, records, page_size=1000)
    return len(records)


def replace_goals_as_set(cur, goals_df, match_ids=None):
    """Replace the full goal set of changed matches inside one transaction.

    Volunteer edits may delete a goal event, so plain upserts alone cannot
    remove stale goal rows.
    """
    if match_ids is None:
        cur.execute(f"SELECT match_id FROM {SCHEMA}.fact_match")
        target_ids = [r[0] for r in cur.fetchall()]
    else:
        target_ids = [int(m) for m in match_ids]

    if not target_ids:
        return 0

    subset = goals_df.loc[goals_df["match_id"].isin(target_ids)]
    records = clean_dataframe(subset)
    columns = list(subset.columns)

    cur.execute(
        f"DELETE FROM {SCHEMA}.fact_goal WHERE match_id = ANY(%s)",
        (target_ids,),
    )
    if records:
        query = sql.SQL("INSERT INTO {}.{} ({}) VALUES %s").format(
            sql.Identifier(SCHEMA),
            sql.Identifier("fact_goal"),
            sql.SQL(", ").join(map(sql.Identifier, columns)),
        )
        execute_values(cur, query, records, page_size=1000)
    return len(records)


def load_core(conn, tables, changed_match_ids=None):
    """Load dimensions, matches, official validation and goal events."""
    with conn.cursor() as cur:
        counts = {}
        counts["dim_league"] = upsert_dataframe(
            cur, "dim_league", tables["dim_league"], "league_shortcut"
        )
        counts["dim_team"] = upsert_dataframe(
            cur, "dim_team", tables["dim_team"], "team_id"
        )
        counts["dim_venue"] = upsert_dataframe(
            cur, "dim_venue", tables["dim_venue"], "venue_id"
        )
        counts["fact_match"] = upsert_dataframe(
            cur, "fact_match", tables["fact_match"], "match_id"
        )
        counts["table_validation"] = upsert_dataframe(
            cur, "table_validation", tables["table_validation"],
            ["league_shortcut", "season_start_year", "team_id"],
        )
        counts["fact_goal"] = replace_goals_as_set(
            cur, tables["fact_goal"], changed_match_ids
        )
    conn.commit()
    return counts


def load_models(conn, elo, params, predictions=None, metrics=None,
                calibration=None, sim_results=None):
    """Upsert Elo history, fitted parameters, backtest artifacts and simulations."""
    with conn.cursor() as cur:
        counts = {}
        counts["elo_rating"] = upsert_dataframe(
            cur, "elo_rating", elo, ["match_id", "team_id"]
        )
        param_rows = [
            {"param_key": key, "param_value": float(value),
             "notes": "Fitted on 2010-2018 training seasons only"}
            for key, value in params.items()
            if isinstance(value, (int, float))
        ]
        counts["model_params"] = upsert_dataframe(
            cur, "model_params", pd.DataFrame(param_rows), "param_key"
        )
        if predictions is not None:
            counts["backtest_predictions"] = upsert_dataframe(
                cur, "backtest_predictions", predictions, "match_id"
            )
        if metrics is not None:
            counts["model_metrics"] = upsert_dataframe(
                cur, "model_metrics", metrics, ["model_name", "data_split"]
            )
        if calibration is not None:
            counts["calibration_bins"] = upsert_dataframe(
                cur, "calibration_bins", calibration,
                ["model_name", "outcome", "probability_bin"],
            )
        if sim_results is not None and len(sim_results):
            counts["sim_results"] = upsert_dataframe(
                cur, "sim_results", sim_results,
                ["league_shortcut", "season_start_year", "as_of_matchday", "team_id"],
            )
    conn.commit()
    return counts


def refresh_marts(conn):
    """Refresh standings and latest-Elo mart tables from the core warehouse."""
    with conn.cursor() as cur:
        cur.execute(f"TRUNCATE TABLE {SCHEMA}.mart_standings")
        cur.execute(
            f"""INSERT INTO {SCHEMA}.mart_standings
                (league_shortcut, season_start_year, team_id, position,
                 played, won, drawn, lost, goals_for, goals_against,
                 goal_difference, points, is_champion)
                WITH agg AS (
                    SELECT league_shortcut, season_start_year, team_id,
                           COUNT(*)::smallint AS played,
                           COUNT(*) FILTER (WHERE result = 'WIN')::smallint AS won,
                           COUNT(*) FILTER (WHERE result = 'DRAW')::smallint AS drawn,
                           COUNT(*) FILTER (WHERE result = 'LOSS')::smallint AS lost,
                           SUM(goals_scored)::smallint AS goals_for,
                           SUM(goals_conceded)::smallint AS goals_against,
                           SUM(goals_scored - goals_conceded)::smallint AS goal_difference,
                           SUM(points)::smallint AS points
                    FROM {SCHEMA}.fact_team_match
                    WHERE result <> 'UNKNOWN'
                    GROUP BY 1, 2, 3
                ), ranked AS (
                    SELECT *,
                           ROW_NUMBER() OVER (
                               PARTITION BY league_shortcut, season_start_year
                               ORDER BY points DESC, goal_difference DESC,
                                        goals_for DESC, team_id
                           )::smallint AS position
                    FROM agg
                )
                SELECT league_shortcut, season_start_year, team_id, position,
                       played, won, drawn, lost, goals_for, goals_against,
                       goal_difference, points, (position = 1) AS is_champion
                FROM ranked"""
        )
        cur.execute(f"TRUNCATE TABLE {SCHEMA}.mart_elo_latest")
        cur.execute(
            f"""INSERT INTO {SCHEMA}.mart_elo_latest
                (team_id, rating_after, match_id, kickoff_utc)
                SELECT DISTINCT ON (e.team_id)
                       e.team_id, e.rating_after, e.match_id, f.kickoff_utc
                FROM {SCHEMA}.elo_rating e
                JOIN {SCHEMA}.fact_match f USING (match_id)
                ORDER BY e.team_id, f.kickoff_utc DESC, f.match_id DESC"""
        )
        cur.execute(f"SELECT COUNT(*) FROM {SCHEMA}.mart_standings")
        standings_count = cur.fetchone()[0]
        cur.execute(f"SELECT COUNT(*) FROM {SCHEMA}.mart_elo_latest")
        elo_count = cur.fetchone()[0]
    conn.commit()
    return {
        "mart_standings": standings_count,
        "mart_elo_latest": elo_count,
    }


if __name__ == "__main__":
    connection = connect()
    try:
        init_schema(connection)
        print("Schema and indexes applied.")
    finally:
        connection.close()
