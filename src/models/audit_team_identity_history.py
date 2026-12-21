import getpass
import psycopg2
import pandas as pd

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    dbname="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

query = """
WITH appearances AS (
    SELECT league_shortcut, season_start_year, home_team_id AS team_id
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE

    UNION ALL

    SELECT league_shortcut, season_start_year, away_team_id AS team_id
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
)
SELECT
    t.team_id,
    t.team_name,
    a.league_shortcut,
    a.season_start_year,
    COUNT(*) AS matches
FROM bundesliga.dim_team t
LEFT JOIN appearances a ON a.team_id = t.team_id
WHERE t.team_id IN (175, 123, 398, 4437)
GROUP BY
    t.team_id,
    t.team_name,
    a.league_shortcut,
    a.season_start_year
ORDER BY
    t.team_id,
    a.season_start_year,
    a.league_shortcut;
"""

df = pd.read_sql_query(query, conn)
conn.close()

print("=" * 75)
print("TEAM IDENTITY HISTORY AUDIT")
print("=" * 75)
print(df.to_string(index=False))

output = "reports/team_identity_history_audit.txt"
with open(output, "w", encoding="utf-8") as f:
    f.write(df.to_string(index=False))

print("\nReport saved:", output)
