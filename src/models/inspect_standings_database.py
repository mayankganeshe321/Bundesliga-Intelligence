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

print("\n" + "=" * 75)
print("1. FACT_MATCH TABLE STRUCTURE")
print("=" * 75)

cur.execute("""
    SELECT column_name, data_type
    FROM information_schema.columns
    WHERE table_schema = 'bundesliga'
      AND table_name = 'fact_match'
    ORDER BY ordinal_position;
""")

for row in cur.fetchall():
    print(row)

print("\n" + "=" * 75)
print("2. EXISTING TABLE_VALIDATION STRUCTURE")
print("=" * 75)

cur.execute("""
    SELECT column_name, data_type
    FROM information_schema.columns
    WHERE table_schema = 'bundesliga'
      AND table_name = 'table_validation'
    ORDER BY ordinal_position;
""")

rows = cur.fetchall()

if rows:
    for row in rows:
        print(row)
else:
    print("table_validation not found or has no visible columns.")

print("\n" + "=" * 75)
print("3. SEASON COVERAGE FROM FACT_MATCH")
print("=" * 75)

cur.execute("""
    SELECT
        league_shortcut,
        season_start_year,
        COUNT(*) AS total_matches,
        COUNT(*) FILTER (WHERE is_finished = TRUE) AS finished_matches,
        COUNT(*) FILTER (
            WHERE is_finished = TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
        ) AS finished_with_ft_score,
        COUNT(*) FILTER (
            WHERE is_finished = FALSE OR is_finished IS NULL
        ) AS unfinished_matches
    FROM bundesliga.fact_match
    GROUP BY league_shortcut, season_start_year
    ORDER BY league_shortcut, season_start_year;
""")

print(
    f"{'LEAGUE':<8} {'SEASON':<8} {'TOTAL':<8} "
    f"{'FINISHED':<10} {'FT SCORED':<11} {'UNFINISHED':<11}"
)

for row in cur.fetchall():
    print(
        f"{row[0]:<8} {row[1]:<8} {row[2]:<8} "
        f"{row[3]:<10} {row[4]:<11} {row[5]:<11}"
    )

print("\n" + "=" * 75)
print("4. EXISTING VALIDATION RECORD COUNT")
print("=" * 75)

cur.execute("""
    SELECT COUNT(*)
    FROM bundesliga.table_validation;
""")

print("table_validation rows:", cur.fetchone()[0])

cur.close()
conn.close()

print("\nDATABASE AUDIT COMPLETE.")
