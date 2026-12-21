import getpass
import psycopg2

# API identity corrections established by our previous audits.
CANONICAL_MAP = {
    123: 175,    # TSG Hoffenheim
    4437: 398,   # Würzburger Kickers
    1067: 66,    # Erzgebirge Aue
}

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    dbname="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

cur = conn.cursor()

cur.execute("""
    SELECT column_name
    FROM information_schema.columns
    WHERE table_schema = 'bundesliga'
      AND table_name = 'dim_team'
""")
columns = [row[0] for row in cur.fetchall()]

id_col = next((c for c in ["team_id", "id"] if c in columns), None)
name_col = next(
    (c for c in ["team_name", "name", "team_full_name"] if c in columns),
    None
)

if not id_col or not name_col:
    print("Could not identify dim_team columns:", columns)
    cur.close()
    conn.close()
    raise SystemExit

cur.execute("""
    SELECT DISTINCT team_id, league_shortcut, season_start_year
    FROM bundesliga.fact_team_match
    ORDER BY team_id, season_start_year
""")

raw_appearances = cur.fetchall()

# Canonicalize IDs before building historical appearances.
history = {}

for raw_id, league, year in raw_appearances:
    canonical_id = CANONICAL_MAP.get(raw_id, raw_id)
    history.setdefault(canonical_id, set()).add((league, year))

cur.execute(
    f'SELECT "{id_col}", "{name_col}" FROM bundesliga.dim_team'
)
raw_names = dict(cur.fetchall())

names = {}
for raw_id, name in raw_names.items():
    canonical_id = CANONICAL_MAP.get(raw_id, raw_id)
    names.setdefault(canonical_id, name)

missing = []

for canonical_id, appearances in history.items():
    for league, year in appearances:
        if year == 2010:
            continue

        previous_exists = any(
            previous_year == year - 1
            for _, previous_year in history[canonical_id]
        )

        if not previous_exists:
            missing.append((league, year, canonical_id))

missing.sort(key=lambda x: (x[0], x[1], x[2]))

print("=" * 95)
print("CANONICAL MISSING PREVIOUS-SEASON HISTORY CLASSIFICATION")
print("=" * 95)
print("Identity mappings applied:", CANONICAL_MAP)
print("Missing records excluding 2010:", len(missing))

for league, year, team_id in missing:
    team_name = names.get(team_id, "NAME NOT FOUND")

    seasons = sorted(
        history[team_id],
        key=lambda x: (x[1], x[0])
    )

    history_text = ", ".join(
        f"{l.upper()}-{y}" for l, y in seasons
    )

    print(
        f"{league.upper()} {year} | "
        f"ID={team_id} | "
        f"{team_name} | "
        f"History: {history_text}"
    )

print("=" * 95)

cur.close()
conn.close()
