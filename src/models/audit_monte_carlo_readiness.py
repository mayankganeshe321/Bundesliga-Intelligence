from pathlib import Path
import getpass
import psycopg2

print("\n========== EXISTING MODEL FILES ==========")

folders = [
    Path("src/models"),
    Path("reports/calibration"),
]

for folder in folders:
    print(f"\n[{folder}]")

    if not folder.exists():
        print("Folder not found")
        continue

    for file in sorted(folder.iterdir()):
        if file.is_file():
            print(f"{file.name:<55} {file.stat().st_size:>10} bytes")

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

try:
    with conn.cursor() as cur:

        print("\n========== SIM_RESULTS TABLE ==========")

        cur.execute("""
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'bundesliga'
                  AND table_name = 'sim_results'
            )
        """)

        exists = cur.fetchone()[0]
        print("Table exists:", exists)

        if exists:
            cur.execute("""
                SELECT
                    column_name,
                    data_type,
                    is_nullable
                FROM information_schema.columns
                WHERE table_schema = 'bundesliga'
                  AND table_name = 'sim_results'
                ORDER BY ordinal_position
            """)

            for row in cur.fetchall():
                print(row)

            cur.execute("""
                SELECT COUNT(*)
                FROM bundesliga.sim_results
            """)

            print("Existing rows:", cur.fetchone()[0])

        print("\n========== MATCH DATA STATUS ==========")

        cur.execute("""
            SELECT
                league_shortcut,
                COUNT(*) AS matches,
                COUNT(*) FILTER (
                    WHERE is_finished IS TRUE
                ) AS finished,
                COUNT(*) FILTER (
                    WHERE is_finished IS NOT TRUE
                ) AS unfinished
            FROM bundesliga.fact_match
            GROUP BY league_shortcut
            ORDER BY league_shortcut
        """)

        for row in cur.fetchall():
            print(row)

finally:
    conn.close()
