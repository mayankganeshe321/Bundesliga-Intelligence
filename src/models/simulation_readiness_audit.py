import getpass
import psycopg2

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    dbname="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

cur = conn.cursor()

print("=" * 75)
print("MONTE CARLO SIMULATION READINESS AUDIT")
print("=" * 75)

for table in ["fact_match", "elo_rating", "sim_results"]:
    print(f"\n{'=' * 20} {table.upper()} {'=' * 20}")

    cur.execute("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'bundesliga'
          AND table_name = %s
        ORDER BY ordinal_position;
    """, (table,))

    for row in cur.fetchall():
        print(row)

print("\nMATCH STATUS BY LEAGUE AND SEASON:")

cur.execute("""
    SELECT
        league_shortcut,
        season_start_year,
        COUNT(*) AS total_matches,
        COUNT(*) FILTER (WHERE is_finished) AS finished_matches,
        COUNT(*) FILTER (WHERE NOT is_finished) AS unfinished_matches,
        COUNT(*) FILTER (
            WHERE home_goals_ft IS NULL OR away_goals_ft IS NULL
        ) AS missing_ft_scores
    FROM bundesliga.fact_match
    GROUP BY league_shortcut, season_start_year
    ORDER BY league_shortcut, season_start_year;
""")

for row in cur.fetchall():
    print(row)

print("\nSIM_RESULTS ROW COUNT:")

cur.execute("SELECT COUNT(*) FROM bundesliga.sim_results;")
print(cur.fetchone()[0])

print("\nELO RATING ROW COUNT:")

cur.execute("SELECT COUNT(*) FROM bundesliga.elo_rating;")
print(cur.fetchone()[0])

cur.close()
conn.close()

