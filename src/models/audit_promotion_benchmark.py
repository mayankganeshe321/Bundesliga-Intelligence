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

            incumbents AS (
                SELECT
                    current.season_start_year,
                    current.team_id
                FROM team_seasons current
                JOIN team_seasons previous
                  ON previous.team_id = current.team_id
                 AND previous.season_start_year =
                     current.season_start_year - 1
                WHERE current.league_shortcut = 'bl1'
                  AND previous.league_shortcut = 'bl1'
            ),

            previous_final_ratings AS (
                SELECT DISTINCT ON (
                    f.season_start_year,
                    e.team_id
                )
                    f.season_start_year,
                    e.team_id,
                    e.rating_after
                FROM bundesliga.elo_rating e
                JOIN bundesliga.fact_match f
                  ON f.match_id = e.match_id
                WHERE f.league_shortcut = 'bl1'
                ORDER BY
                    f.season_start_year,
                    e.team_id,
                    f.kickoff_utc DESC,
                    f.match_id DESC
            ),

            league_benchmarks AS (
                SELECT
                    i.season_start_year,
                    COUNT(*) AS incumbent_teams,
                    AVG(r.rating_after) AS incumbent_average
                FROM incumbents i
                JOIN previous_final_ratings r
                  ON r.season_start_year =
                     i.season_start_year - 1
                 AND r.team_id = i.team_id
                GROUP BY i.season_start_year
            ),

            current_opening AS (
                SELECT DISTINCT ON (
                    f.season_start_year,
                    e.team_id
                )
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
                b.incumbent_teams,
                ROUND(b.incumbent_average::numeric, 2)
                    AS proposed_starting_rating,
                ROUND(o.rating_before::numeric, 2)
                    AS existing_opening_rating,
                ROUND(
                    (o.rating_before - b.incumbent_average)::numeric,
                    2
                ) AS existing_minus_proposed

            FROM promoted p
            JOIN bundesliga.dim_team t
              ON t.team_id = p.team_id
            LEFT JOIN league_benchmarks b
              ON b.season_start_year = p.season_start_year
            LEFT JOIN current_opening o
              ON o.season_start_year = p.season_start_year
             AND o.team_id = p.team_id

            ORDER BY p.season_start_year, t.team_name
        """)

        rows = cur.fetchall()

        print("\\n========== PROMOTION INITIALIZATION BENCHMARK ==========")

        for row in rows:
            print(row)

        print("\\nTotal promotion records:", len(rows))

finally:
    conn.close()
