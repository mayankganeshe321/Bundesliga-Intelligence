import getpass
import psycopg2

config = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

password = getpass.getpass("PostgreSQL password: ")
conn = psycopg2.connect(**config, password=password)

try:
    with conn.cursor() as cur:

        print("\n========== COLUMN DEFAULTS ==========")

        cur.execute("""
            SELECT
                column_name,
                column_default,
                is_identity,
                is_nullable
            FROM information_schema.columns
            WHERE table_schema = 'bundesliga'
              AND table_name = 'elo_rating'
            ORDER BY ordinal_position
        """)

        for row in cur.fetchall():
            print(row)

        print("\n========== DUPLICATE MATCH-TEAM PAIRS ==========")

        cur.execute("""
            SELECT COUNT(*)
            FROM (
                SELECT match_id, team_id
                FROM bundesliga.elo_rating
                GROUP BY match_id, team_id
                HAVING COUNT(*) > 1
            ) duplicates
        """)

        print("Duplicate pairs:", cur.fetchone()[0])

        print("\n========== CURRENT TABLE SUMMARY ==========")

        cur.execute("""
            SELECT
                COUNT(*) AS records,
                COUNT(DISTINCT match_id) AS matches,
                COUNT(DISTINCT team_id) AS teams,
                MIN(rating_before) AS minimum_rating,
                MAX(rating_after) AS maximum_rating
            FROM bundesliga.elo_rating
        """)

        print(cur.fetchone())

finally:
    conn.close()
