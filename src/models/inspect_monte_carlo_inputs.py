import getpass
import psycopg2

password = getpass.getpass("PostgreSQL password: ")

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=password
)

cur = conn.cursor()

print("\n========== ELO TABLE STRUCTURE ==========")

cur.execute("""
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'bundesliga'
  AND table_name = 'elo_rating'
ORDER BY ordinal_position;
""")

for row in cur.fetchall():
    print(row)

print("\n========== ELO COVERAGE BY LEAGUE AND SEASON ==========")

cur.execute("""
SELECT
    fm.league_shortcut,
    fm.season_start_year,
    COUNT(DISTINCT er.match_id) AS matches,
    COUNT(DISTINCT er.team_id) AS teams,
    MIN(fm.kickoff_utc) AS first_match,
    MAX(fm.kickoff_utc) AS last_match
FROM bundesliga.elo_rating er
JOIN bundesliga.fact_match fm
    ON fm.match_id = er.match_id
GROUP BY fm.league_shortcut, fm.season_start_year
ORDER BY fm.league_shortcut, fm.season_start_year;
""")

for row in cur.fetchall():
    print(row)

print("\n========== SAMPLE ELO RECORDS ==========")

cur.execute("""
SELECT
    fm.league_shortcut,
    fm.season_start_year,
    fm.match_id,
    fm.kickoff_utc,
    dt.team_name,
    er.rating_before,
    er.rating_after
FROM bundesliga.elo_rating er
JOIN bundesliga.fact_match fm
    ON fm.match_id = er.match_id
JOIN bundesliga.dim_team dt
    ON dt.team_id = er.team_id
ORDER BY fm.kickoff_utc, fm.match_id, er.team_id
LIMIT 12;
""")

for row in cur.fetchall():
    print(row)

print("\n========== SIMULATION TABLE STRUCTURE ==========")

cur.execute("""
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'bundesliga'
  AND table_name = 'sim_results'
ORDER BY ordinal_position;
""")

for row in cur.fetchall():
    print(row)

print("\n========== SIMULATION TABLE CONSTRAINTS ==========")

cur.execute("""
SELECT conname, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'bundesliga.sim_results'::regclass;
""")

for row in cur.fetchall():
    print(row)

cur.close()
conn.close()

print("\nREAD-ONLY INSPECTION COMPLETED.")
