import getpass
import psycopg2

config = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

password = getpass.getpass("PostgreSQL password: ")
conn = psycopg2.connect(**config, password=password)

try:
    with conn.cursor() as cur:

        cur.execute("""
            WITH team_seasons AS (
                SELECT DISTINCT
                    season_start_year,
                    league_shortcut,
                    home_team_id AS team_id
                FROM bundesliga.fact_match

                UNION

                SELECT DISTINCT
                    season_start_year,
                    league_shortcut,
                    away_team_id AS team_id
                FROM bundesliga.fact_match
            ),

            promoted AS (
                SELECT
                    current.season_start_year,
                    current.team_id
                FROM team_seasons current
                JOIN team_seasons previous
                  ON previous.team_id = current.team_id
                 AND previous.season_start_year =
                     current.season_start_year - 1
                WHERE current.league_shortcut = 'bl1'
                  AND previous.league_shortcut = 'bl2'
            ),

            opening_ratings AS (
                SELECT DISTINCT ON (f.season_start_year, e.team_id)
                    f.season_start_year,
                    e.team_id,
                    e.rating_before
                FROM bundesliga.elo_rating e
                JOIN bundesliga.fact_match f
                  ON f.match_id = e.match_id
                WHERE f.league_shortcut = 'bl1'
                ORDER BY
                    f.season_start_year,
                    e.team_id,
                    f.kickoff_utc,
                    f.match_id
            )

            SELECT
                p.season_start_year,
                p.team_id,
                t.team_name,
                o.rating_before AS current_opening_rating
            FROM promoted p
            JOIN bundesliga.dim_team t
              ON t.team_id = p.team_id
            LEFT JOIN opening_ratings o
              ON o.season_start_year = p.season_start_year
             AND o.team_id = p.team_id
            ORDER BY p.season_start_year, t.team_name
        """)

        rows = cur.fetchall()

        print("\n========== BL2 TO BL1 PROMOTION AUDIT ==========")
        print("Promoted team-season records:", len(rows))

        for row in rows:
            print(row)

finally:
    conn.close()
