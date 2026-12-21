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

cur.execute("""
SELECT
    COUNT(*) AS finished_matches,
    COUNT(*) FILTER (
        WHERE kickoff_utc IS NULL
    ) AS missing_kickoff,
    COUNT(*) FILTER (
        WHERE home_goals_ft IS NULL
           OR away_goals_ft IS NULL
    ) AS missing_scores
FROM bundesliga.fact_match
WHERE is_finished = TRUE;
""")

print("\nFINISHED MATCH CHRONOLOGY AUDIT")
print(cur.fetchone())

cur.close()
conn.close()
