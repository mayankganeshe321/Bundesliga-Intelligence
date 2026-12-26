
import getpass
from pathlib import Path
import os
from urllib.parse import urlparse, parse_qs

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from psycopg2 import sql
from dotenv import load_dotenv


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "processed"

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

SCHEMA = "bundesliga"


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def prepare_dataframe(filename):
    path = DATA_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"CSV not found: {path}")

    return pd.read_csv(path, low_memory=False)


def clean_dataframe(df):
    """Convert pandas values into PostgreSQL-compatible values."""

    df = df.astype(object).where(pd.notna(df), None)

    records = []

    for row in df.itertuples(index=False, name=None):
        clean_row = []

        for value in row:
            if value is None:
                clean_row.append(None)
            elif isinstance(value, pd.Timestamp):
                clean_row.append(value.to_pydatetime())
            elif hasattr(value, "item"):
                clean_row.append(value.item())
            else:
                clean_row.append(value)

        records.append(tuple(clean_row))

    return records


def convert_nullable_integer(df, columns):
    """Convert nullable numeric columns into Python integers or None."""

    for column in columns:
        numeric = pd.to_numeric(df[column], errors="raise")

        df[column] = pd.Series(
            [None if pd.isna(value) else int(value) for value in numeric],
            index=df.index,
            dtype=object,
        )

    return df


def insert_dataframe(cursor, table, df, primary_key):
    """Insert records using safely quoted PostgreSQL identifiers."""

    columns = list(df.columns)
    records = clean_dataframe(df)

    if not records:
        print(f"{table}: no records to insert")
        return 0

    if primary_key not in columns:
        raise ValueError(f"Primary key column missing: {primary_key}")

    update_columns = [
        column for column in columns if column != primary_key
    ]

    if update_columns:
        conflict_action = sql.SQL("DO UPDATE SET {}").format(
            sql.SQL(", ").join(
                sql.SQL("{} = EXCLUDED.{}").format(
                    sql.Identifier(column),
                    sql.Identifier(column),
                )
                for column in update_columns
            )
        )
    else:
        conflict_action = sql.SQL("DO NOTHING")

    query = sql.SQL("""
        INSERT INTO {}.{} ({})
        VALUES %s
        ON CONFLICT ({})
        {}
    """).format(
        sql.Identifier(SCHEMA),
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.Identifier(primary_key),
        conflict_action,
    )

    execute_values(cursor, query, records, page_size=1000)

    print(f"{table}: {len(records):,} records processed")

    return len(records)


# ============================================================
# MAIN ETL PIPELINE
# ============================================================

def main():

    print("=" * 65)
    print("BUNDESLIGA POSTGRESQL ETL PIPELINE")
    print("=" * 65)

    load_dotenv()
    database_url = os.getenv("DATABASE_URL")

    if database_url:
        database_url = database_url.replace(
            "postgresql+psycopg2://",
            "postgresql://",
        ).replace(
            "postgresql+pg8000://",
            "postgresql://",
        )
        connection = psycopg2.connect(database_url)
    else:
        password = getpass.getpass("PostgreSQL password: ")
        connection = psycopg2.connect(
            **DB_CONFIG,
            password=password
        )

    cursor = connection.cursor()

    run_id = None

    try:
        cursor.execute(
            (PROJECT_ROOT / "sql" / "01_schema.sql").read_text(
                encoding="utf-8"
            )
        )
        connection.commit()

        # ----------------------------------------------------
        # START ETL LOG
        # ----------------------------------------------------

        cursor.execute(
            f"""
            INSERT INTO {SCHEMA}.etl_run_log
            (process_name, status, records_processed)
            VALUES (%s, %s, %s)
            RETURNING run_id
            """,
            ("BUNDESLIGA_CSV_TO_POSTGRESQL", "RUNNING", 0)
        )

        run_id = cursor.fetchone()[0]
        connection.commit()

        total_processed = 0

        # ----------------------------------------------------
        # 1. LEAGUE DIMENSION
        # ----------------------------------------------------

        print("\n[1/5] LOADING LEAGUES")

        leagues = [
            ("bl1", "Bundesliga"),
            ("bl2", "2. Bundesliga"),
        ]

        execute_values(
            cursor,
            f"""
            INSERT INTO {SCHEMA}.dim_league
            (league_shortcut, league_name)
            VALUES %s
            ON CONFLICT (league_shortcut)
            DO UPDATE SET league_name = EXCLUDED.league_name
            """,
            leagues
        )

        total_processed += len(leagues)

        # ----------------------------------------------------
        # 2. TEAM DIMENSION
        # ----------------------------------------------------

        print("\n[2/5] LOADING TEAMS")

        teams = prepare_dataframe("dim_team.csv")

        missing_short = (
            teams["short_name"].isna()
            | teams["short_name"].astype(str).str.strip().eq("")
        )

        if missing_short.any():

            print("\nWARNING: Missing team short names found.")

            print(
                teams.loc[
                    missing_short,
                    ["team_id", "team_name", "short_name"]
                ].to_string(index=False)
            )

            teams.loc[missing_short, "short_name"] = (
                teams.loc[missing_short, "team_name"]
            )

            print("Fallback applied: team_name used as short_name.")

        total_processed += insert_dataframe(
            cursor,
            "dim_team",
            teams,
            "team_id"
        )

        # ----------------------------------------------------
        # 3. VENUE DIMENSION
        # ----------------------------------------------------

        print("\n[3/5] LOADING VENUES")

        venues = prepare_dataframe("dim_venue_final.csv")

        total_processed += insert_dataframe(
            cursor,
            "dim_venue",
            venues,
            "venue_id"
        )

        # ----------------------------------------------------
        # 4. MATCH FACT
        # ----------------------------------------------------

        print("\n[4/5] LOADING MATCHES")

        matches = prepare_dataframe("fact_match.csv")

        matches = convert_nullable_integer(
            matches,
            ["attendance", "venue_id"]
        )

        for column in ["kickoff_utc", "last_update_utc"]:

            matches[column] = pd.to_datetime(
                matches[column],
                utc=True,
                errors="raise"
            )

        total_processed += insert_dataframe(
            cursor,
            "fact_match",
            matches,
            "match_id"
        )

        # ----------------------------------------------------
        # 5. GOAL FACT
        # ----------------------------------------------------

        print("\n[5/5] LOADING GOAL EVENTS")

        goals = prepare_dataframe("fact_goal.csv")

        goals = convert_nullable_integer(
            goals,
            [
                "scoring_team_id",
                "match_minute",
                "score_team1",
                "score_team2"
            ]
        )

        total_processed += insert_dataframe(
            cursor,
            "fact_goal",
            goals,
            "goal_id"
        )

        # ----------------------------------------------------
        # VERIFY DATABASE COUNTS
        # ----------------------------------------------------

        print("\n" + "=" * 65)
        print("DATABASE ROW COUNT VERIFICATION")
        print("=" * 65)

        tables = [
            "dim_league",
            "dim_team",
            "dim_venue",
            "fact_match",
            "fact_goal",
        ]

        database_counts = {}

        for table in tables:

            cursor.execute(
                f"SELECT COUNT(*) FROM {SCHEMA}.{table}"
            )

            count = cursor.fetchone()[0]

            database_counts[table] = count

            print(f"{table:<20} {count:>10,}")

        # ----------------------------------------------------
        # VERIFY EXPECTED COUNTS
        # ----------------------------------------------------

        expected = {
            "dim_league": 2,
            "dim_team": 55,
            "dim_venue": 274,
            "fact_match": 9792,
            "fact_goal": 27983,
        }

        mismatches = {
            table: (expected[table], database_counts[table])
            for table in expected
            if expected[table] != database_counts[table]
        }

        if mismatches:
            raise ValueError(
                f"Row count verification failed: {mismatches}"
            )

        # ----------------------------------------------------
        # COMPLETE ETL LOG
        # ----------------------------------------------------

        cursor.execute(
            f"""
            UPDATE {SCHEMA}.etl_run_log
            SET status = %s,
                records_processed = %s,
                completed_at = CURRENT_TIMESTAMP
            WHERE run_id = %s
            """,
            ("SUCCESS", total_processed, run_id)
        )

        connection.commit()

        print("\n" + "=" * 65)
        print("ETL PIPELINE COMPLETED SUCCESSFULLY")
        print(f"Run ID: {run_id}")
        print(f"Total records processed: {total_processed:,}")
        print("=" * 65)

    except Exception as error:

        connection.rollback()

        if run_id is not None:

            try:
                cursor.execute(
                    f"""
                    UPDATE {SCHEMA}.etl_run_log
                    SET status = %s,
                        error_message = %s,
                        completed_at = CURRENT_TIMESTAMP
                    WHERE run_id = %s
                    """,
                    ("FAILED", str(error)[:5000], run_id)
                )

                connection.commit()

            except Exception:
                connection.rollback()

        print("\nETL PIPELINE FAILED")
        print(f"Error: {error}")

        raise

    finally:

        cursor.close()
        connection.close()


if __name__ == "__main__":
    main()
