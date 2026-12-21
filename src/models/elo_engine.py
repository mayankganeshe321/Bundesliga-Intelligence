import getpass
from collections import defaultdict
from decimal import Decimal

import psycopg2
from psycopg2.extras import execute_values

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

SCHEMA = "bundesliga"

INITIAL_RATING = 1500.0
K_FACTOR = 15.0
HOME_ADVANTAGE = 60.0
ELO_SCALE = 400.0

CANONICAL_MAP = {
    123: 175,
    4437: 398,
    1067: 66,
}


def canonical(team_id):
    return CANONICAL_MAP.get(team_id, team_id)


def expected_home_score(home_rating, away_rating):
    difference = (
        home_rating + HOME_ADVANTAGE - away_rating
    )
    return 1.0 / (
        1.0 + 10 ** (-difference / ELO_SCALE)
    )


def actual_home_score(home_goals, away_goals):
    if home_goals > away_goals:
        return 1.0
    if home_goals < away_goals:
        return 0.0
    return 0.5


def goal_difference_multiplier(home_goals, away_goals):
    difference = abs(home_goals - away_goals)

    if difference <= 1:
        return 1.0
    if difference == 2:
        return 1.5

    return (11.0 + difference) / 8.0


def fetch_matches(cursor):
    cursor.execute("""
        SELECT
            match_id,
            season_start_year,
            league_shortcut,
            kickoff_utc,
            home_team_id,
            away_team_id,
            home_goals_ft,
            away_goals_ft
        FROM bundesliga.fact_match
        WHERE is_finished IS TRUE
          AND home_goals_ft IS NOT NULL
          AND away_goals_ft IS NOT NULL
        ORDER BY kickoff_utc, match_id
    """)

    return cursor.fetchall()


def fetch_team_seasons(cursor):
    cursor.execute("""
        SELECT DISTINCT
            season_start_year,
            league_shortcut,
            home_team_id AS team_id
        FROM bundesliga.fact_match

        UNION

        SELECT DISTINCT
            season_start_year,
            league_shortcut,
            away_team_id AS team_id
        FROM bundesliga.fact_match
    """)

    seasons = defaultdict(set)

    for year, league, team_id in cursor.fetchall():
        seasons[(year, league)].add(canonical(team_id))

    return seasons


def calculate_elo_history(matches, seasons):
    ratings = defaultdict(lambda: INITIAL_RATING)

    grouped = defaultdict(list)

    for match in matches:
        grouped[match[3]].append(match)

    initialized_seasons = set()
    history = []

    for kickoff in sorted(grouped):
        batch = grouped[kickoff]

        # All matches at this kickoff use the same
        # pre-kickoff rating state.
        year = batch[0][1]

        if year not in initialized_seasons:
            if year >= 2011:
                promoted = (
                    seasons[(year - 1, "bl2")]
                    & seasons[(year, "bl1")]
                )

                incumbents = (
                    seasons[(year - 1, "bl1")]
                    & seasons[(year, "bl1")]
                )

                if promoted and incumbents:
                    league_average = sum(
                        ratings[team]
                        for team in incumbents
                    ) / len(incumbents)

                    for team in promoted:
                        ratings[team] = league_average

            initialized_seasons.add(year)

        pending_updates = defaultdict(float)
        batch_history = []

        for match in batch:
            (
                match_id,
                season,
                league,
                match_time,
                raw_home_id,
                raw_away_id,
                home_goals,
                away_goals,
            ) = match

            home_id = canonical(raw_home_id)
            away_id = canonical(raw_away_id)

            if home_id == away_id:
                raise ValueError(
                    f"Same canonical team in match {match_id}"
                )

            home_before = ratings[home_id]
            away_before = ratings[away_id]

            expected = expected_home_score(
                home_before,
                away_before,
            )

            actual = actual_home_score(
                home_goals,
                away_goals,
            )

            multiplier = goal_difference_multiplier(
                home_goals,
                away_goals,
            )

            change = (
                K_FACTOR
                * multiplier
                * (actual - expected)
            )

            pending_updates[home_id] += change
            pending_updates[away_id] -= change

            # Preserve the original source team IDs
            # in the database, even when rating state
            # uses canonical identity.
            batch_history.append((
                match_id,
                raw_home_id,
                home_before,
                home_before + change,
                change,
                K_FACTOR,
            ))

            batch_history.append((
                match_id,
                raw_away_id,
                away_before,
                away_before - change,
                -change,
                K_FACTOR,
            ))

        # Apply updates only after the entire
        # simultaneous kickoff batch is calculated.
        for team_id, change in pending_updates.items():
            ratings[team_id] += change

        history.extend(batch_history)

    return history, ratings


def replace_database_history(cursor, history):
    # Build a temporary staging table using the
    # existing database column types.
    cursor.execute("""
        CREATE TEMP TABLE elo_rating_stage
        ON COMMIT DROP
        AS
        SELECT
            match_id,
            team_id,
            rating_before,
            rating_after,
            rating_change,
            0::numeric AS k_factor
        FROM bundesliga.elo_rating
        WITH NO DATA
    """)

    execute_values(
        cursor,
        """
        INSERT INTO elo_rating_stage (
            match_id,
            team_id,
            rating_before,
            rating_after,
            rating_change,
            k_factor
        )
        VALUES %s
        """,
        history,
        page_size=2000,
    )

    cursor.execute("""
        SELECT COUNT(*)
        FROM elo_rating_stage
    """)

    staged_count = cursor.fetchone()[0]

    if staged_count != len(history):
        raise RuntimeError("Staging record count mismatch.")

    cursor.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT match_id, team_id
            FROM elo_rating_stage
            GROUP BY match_id, team_id
            HAVING COUNT(*) > 1
        ) duplicates
    """)

    duplicate_count = cursor.fetchone()[0]

    if duplicate_count:
        raise RuntimeError(
            f"Duplicate match-team pairs: {duplicate_count}"
        )

    # Add the PDF-required column if it does not exist.
    cursor.execute("""
        ALTER TABLE bundesliga.elo_rating
        ADD COLUMN IF NOT EXISTS k_factor numeric
    """)

    # Replace only after the staging table is validated.
    cursor.execute("""
        DELETE FROM bundesliga.elo_rating
    """)

    cursor.execute("""
        INSERT INTO bundesliga.elo_rating (
            match_id,
            team_id,
            rating_before,
            rating_after,
            rating_change,
            k_factor
        )
        SELECT
            match_id,
            team_id,
            rating_before,
            rating_after,
            rating_change,
            k_factor
        FROM elo_rating_stage
    """)

    cursor.execute("""
        ALTER TABLE bundesliga.elo_rating
        ALTER COLUMN k_factor SET NOT NULL
    """)

    # Ensure each match-team pair is unique.
    cursor.execute("""
        SELECT COUNT(*)
        FROM pg_constraint
        WHERE conrelid = 'bundesliga.elo_rating'::regclass
          AND conname = 'uq_elo_match_team'
    """)

    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            ALTER TABLE bundesliga.elo_rating
            ADD CONSTRAINT uq_elo_match_team
            UNIQUE (match_id, team_id)
        """)

    return staged_count


def main():
    password = getpass.getpass("PostgreSQL password: ")

    conn = psycopg2.connect(
        **DB_CONFIG,
        password=password,
    )

    try:
        with conn.cursor() as cur:
            matches = fetch_matches(cur)
            seasons = fetch_team_seasons(cur)

            print("\n========== FINAL ELO ENGINE ==========")
            print("Completed matches:", len(matches))
            print("K-factor:", K_FACTOR)
            print("Home advantage:", HOME_ADVANTAGE)

            history, final_ratings = calculate_elo_history(
                matches,
                seasons,
            )

            expected_records = len(matches) * 2

            if len(history) != expected_records:
                raise RuntimeError(
                    "Elo history record count mismatch."
                )

            if len(matches) != 9792:
                raise RuntimeError(
                    f"Unexpected match count: {len(matches)}"
                )

            inserted = replace_database_history(
                cur,
                history,
            )

            cur.execute("""
                SELECT
                    COUNT(*),
                    COUNT(DISTINCT match_id),
                    COUNT(DISTINCT team_id),
                    MIN(rating_before),
                    MAX(rating_after),
                    MIN(k_factor),
                    MAX(k_factor)
                FROM bundesliga.elo_rating
            """)

            summary = cur.fetchone()

            if summary[0] != expected_records:
                raise RuntimeError(
                    "Final database record count mismatch."
                )

            if summary[1] != len(matches):
                raise RuntimeError(
                    "Final distinct match count mismatch."
                )

            if summary[5] != Decimal(str(K_FACTOR)):
                raise RuntimeError("Incorrect stored K-factor.")

            if summary[6] != Decimal(str(K_FACTOR)):
                raise RuntimeError("Incorrect stored K-factor.")

            conn.commit()

            print("\n========== DATABASE VALIDATION ==========")
            print("Staged records:", inserted)
            print("Final records:", summary[0])
            print("Distinct matches:", summary[1])
            print("Distinct source team IDs:", summary[2])
            print("Minimum rating before:", summary[3])
            print("Maximum rating after:", summary[4])
            print("Stored K-factor range:", summary[5:7])

            print("\n========== FINAL STATUS ==========")
            print("Elo engine: SUCCESS")
            print("Database transaction: COMMITTED")

    except Exception:
        conn.rollback()
        print("\nERROR: Transaction rolled back.")
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    main()
