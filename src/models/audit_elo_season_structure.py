import getpass
import psycopg2

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

password = getpass.getpass("PostgreSQL password: ")
conn = psycopg2.connect(**DB_CONFIG, password=password)

try:
    with conn.cursor() as cur:
        cur.execute("""
            WITH team_seasons AS (
                SELECT DISTINCT
                    team_id,
                    season_start_year,
                    league_shortcut
                FROM (
                    SELECT home_team_id AS team_id,
                           season_start_year,
                           league_shortcut
                    FROM bundesliga.fact_match
                    WHERE is_finished IS TRUE

                    UNION ALL

                    SELECT away_team_id AS team_id,
                           season_start_year,
                           league_shortcut
                    FROM bundesliga.fact_match
                    WHERE is_finished IS TRUE
                ) x
            )
            SELECT
                t.team_id,
                t.team_name,
                p.season_start_year AS previous_season,
                p.league_shortcut AS previous_league,
                c.season_start_year AS current_season,
                c.league_shortcut AS current_league
            FROM team_seasons c
            JOIN team_seasons p
              ON p.team_id = c.team_id
             AND p.season_start_year = c.season_start_year - 1
            JOIN bundesliga.dim_team t
              ON t.team_id = c.team_id
            WHERE p.league_shortcut <> c.league_shortcut
            ORDER BY c.season_start_year, c.league_shortcut, t.team_name
        """)

        rows = cur.fetchall()

        print("\n========== VERIFIED PROMOTION / RELEGATION TRANSITIONS ==========")
        for row in rows:
            print(row)

        print(f"\nTotal transitions: {len(rows)}")

finally:
    conn.close()
