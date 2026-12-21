import getpass
import psycopg2
import pandas as pd

password = getpass.getpass("PostgreSQL password: ")

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=password
)

query = """
WITH team_matches AS (
    SELECT league_shortcut, season_start_year,
           home_team_id AS team_id
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE

    UNION ALL

    SELECT league_shortcut, season_start_year,
           away_team_id AS team_id
    FROM bundesliga.fact_match
    WHERE is_finished = TRUE
),
profiles AS (
    SELECT
        league_shortcut,
        season_start_year,
        team_id,
        COUNT(*) AS played
    FROM team_matches
    GROUP BY league_shortcut, season_start_year, team_id
),
missing AS (
    SELECT
        c.league_shortcut,
        c.season_start_year,
        c.team_id,
        t.team_name
    FROM profiles c
    JOIN bundesliga.dim_team t
        ON t.team_id = c.team_id
    LEFT JOIN profiles p
        ON p.team_id = c.team_id
       AND p.season_start_year = c.season_start_year - 1
    WHERE c.season_start_year BETWEEN 2010 AND 2025
      AND p.team_id IS NULL
)
SELECT
    m.league_shortcut AS current_league,
    m.season_start_year AS current_season,
    m.team_id AS current_team_id,
    m.team_name AS current_team_name,
    old.team_id AS possible_previous_team_id,
    old_team.team_name AS possible_previous_team_name,
    old.league_shortcut AS possible_previous_league,
    old.season_start_year AS possible_previous_season,
    old.played AS previous_matches
FROM missing m
LEFT JOIN bundesliga.dim_team old_team
    ON LOWER(TRIM(old_team.team_name)) = LOWER(TRIM(m.team_name))
LEFT JOIN profiles old
    ON old.team_id = old_team.team_id
   AND old.season_start_year = m.season_start_year - 1
ORDER BY
    m.league_shortcut,
    m.season_start_year,
    m.team_name;
"""

try:
    cur = conn.cursor()
    cur.execute(query)
    columns = [d[0] for d in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=columns)

    print("\n" + "=" * 75)
    print("MISSING TEAM IDENTITY AUDIT")
    print("=" * 75)

    print("Missing current team records:", df[
        ["current_league", "current_season", "current_team_id"]
    ].drop_duplicates().shape[0])

    print("\nPOSSIBLE SAME-NAME PREVIOUS-SEASON MATCHES")
    print(df.to_string(index=False))

    print("\nEXACT SAME-NAME MATCHES FOUND:",
          df["possible_previous_team_id"].notna().sum())

    print("\nAUDIT COMPLETED - DATABASE UNCHANGED")

finally:
    conn.close()
