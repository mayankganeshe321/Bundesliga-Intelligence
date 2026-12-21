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
WITH team_matches AS (
    SELECT league_shortcut, season_start_year, home_team_id AS team_id
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE

    UNION ALL

    SELECT league_shortcut, season_start_year, away_team_id AS team_id
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
),
canonical AS (
    SELECT
        league_shortcut,
        season_start_year,
        CASE
            WHEN team_id = 123 THEN 175
            WHEN team_id = 4437 THEN 398
            WHEN team_id = 1067 THEN 66
            ELSE team_id
        END AS canonical_team_id,
        COUNT(*) AS played
    FROM team_matches
    GROUP BY
        league_shortcut,
        season_start_year,
        CASE
            WHEN team_id = 123 THEN 175
            WHEN team_id = 4437 THEN 398
            WHEN team_id = 1067 THEN 66
            ELSE team_id
        END
),
audit AS (
    SELECT
        c.league_shortcut,
        c.season_start_year,
        c.canonical_team_id,
        c.played AS current_matches,
        p.played AS previous_matches
    FROM canonical c
    LEFT JOIN canonical p
        ON p.canonical_team_id = c.canonical_team_id
        AND p.season_start_year = c.season_start_year - 1
)
SELECT
    league_shortcut,
    season_start_year,
    canonical_team_id,
    current_matches,
    previous_matches,
    CASE
        WHEN previous_matches IS NULL THEN 'MISSING'
        ELSE 'AVAILABLE'
    END AS previous_season_status
FROM audit
ORDER BY league_shortcut, season_start_year, canonical_team_id;
"""

df = pd.read_sql_query(query, conn)
conn.close()

available = (df["previous_season_status"] == "AVAILABLE").sum()
missing = (df["previous_season_status"] == "MISSING").sum()

summary = (
    df.groupby(["league_shortcut", "season_start_year"])
      .agg(
          teams=("canonical_team_id", "nunique"),
          missing=("previous_season_status",
                   lambda x: (x == "MISSING").sum())
      )
      .reset_index()
)

print("=" * 80)
print("FINAL THREE-IDENTITY CANONICAL AUDIT")
print("=" * 80)

print("\nOVERALL SUMMARY")
print("Team-season records:", len(df))
print("Previous season available:", available)
print("Previous season missing:", missing)
print("Availability percentage:", round(available / len(df) * 100, 2))

print("\nSEASON SUMMARY")
print(summary.to_string(index=False))

print("\nREMAINING MISSING RECORDS")
print(
    df[df["previous_season_status"] == "MISSING"]
    .to_string(index=False)
)

output = "reports/final_canonical_previous_season_audit.txt"

with open(output, "w", encoding="utf-8") as f:
    f.write("OVERALL SUMMARY\n")
    f.write(f"Total: {len(df)}\n")
    f.write(f"Available: {available}\n")
    f.write(f"Missing: {missing}\n")
    f.write(f"Availability: {available / len(df) * 100:.2f}%\n\n")
    f.write("SEASON SUMMARY\n")
    f.write(summary.to_string(index=False))
    f.write("\n\nREMAINING MISSING RECORDS\n")
    f.write(
        df[df["previous_season_status"] == "MISSING"]
        .to_string(index=False)
    )

print("\nReport saved:", output)
