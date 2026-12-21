import json
import getpass
from pathlib import Path

import psycopg2

with open("data/raw/bl2_2010.json", "r", encoding="utf-8") as f:
    matches = json.load(f)

raw_scores = {}

for match in matches:
    results = match.get("matchResults", [])

    full_time = [
        r for r in results
        if r.get("resultName") == "Endergebnis"
    ]

    if len(full_time) != 1:
        raise ValueError(
            f"Match {match['matchID']}: "
            f"Expected exactly one Endergebnis, found {len(full_time)}"
        )

    result = full_time[0]

    raw_scores[match["matchID"]] = (
        result["pointsTeam1"],
        result["pointsTeam2"]
    )

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    dbname="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

cur = conn.cursor()

cur.execute("""
    SELECT
        match_id,
        home_goals_ft,
        away_goals_ft
    FROM bundesliga.fact_match
    WHERE league_shortcut = 'bl2'
      AND season_start_year = 2010
    ORDER BY match_id;
""")

db_scores = {
    row[0]: (row[1], row[2])
    for row in cur.fetchall()
}

cur.close()
conn.close()

print("=" * 75)
print("BL2 2010 RAW JSON VS POSTGRESQL SCORE AUDIT")
print("=" * 75)

print("Raw JSON matches:", len(raw_scores))
print("Database matches:", len(db_scores))

common_ids = set(raw_scores) & set(db_scores)

missing_db = set(raw_scores) - set(db_scores)
missing_raw = set(db_scores) - set(raw_scores)

mismatches = [
    (match_id, raw_scores[match_id], db_scores[match_id])
    for match_id in common_ids
    if raw_scores[match_id] != db_scores[match_id]
]

print("Common match IDs:", len(common_ids))
print("Missing in database:", len(missing_db))
print("Missing in raw JSON:", len(missing_raw))
print("Score mismatches:", len(mismatches))

if mismatches:
    print("\nFirst mismatches:")
    for item in mismatches[:10]:
        print(item)

print("\nRAW JSON TOTAL GOALS:",
      sum(x[0] + x[1] for x in raw_scores.values()))

print("DATABASE TOTAL GOALS:",
      sum(x[0] + x[1] for x in db_scores.values()))

if not missing_db and not missing_raw and not mismatches:
    print("\nRESULT: EXACT MATCH — RAW JSON AND DATABASE AGREE.")
else:
    print("\nRESULT: DISCREPANCY FOUND — INVESTIGATION REQUIRED.")

