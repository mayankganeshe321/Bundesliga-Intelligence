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
                SELECT DISTINCT team_id, season_start_year, league_shortcut
                FROM (
                    SELECT home_team_id AS team_id,
                           season_start_year, league_shortcut
                    FROM bundesliga.fact_match
                    WHERE is_finished IS TRUE

                    UNION ALL

                    SELECT away_team_id AS team_id,
                           season_start_year, league_shortcut
                    FROM bundesliga.fact_match
                    WHERE is_finished IS TRUE
                ) x
            ),
            first_bl1 AS (
                SELECT
                    m.season_start_year,
                    x.team_id,
                    MIN(m.kickoff_utc) AS first_kickoff
                FROM bundesliga.fact_match m
                CROSS JOIN LATERAL (
                    VALUES (m.home_team_id), (m.away_team_id)
                ) x(team_id)
                WHERE m.league_shortcut = 'bl1'
                  AND m.is_finished IS TRUE
                GROUP BY m.season_start_year, x.team_id
            ),
            ratings AS (
                SELECT
                    f.season_start_year,
                    f.team_id,
                    t.team_name,
                    e.rating_before,
                    COALESCE(p.league_shortcut, 'NO_PRIOR_HISTORY') AS previous_league
                FROM first_bl1 f
                JOIN bundesliga.fact_match m
                  ON m.league_shortcut = 'bl1'
                 AND m.season_start_year = f.season_start_year
                 AND m.kickoff_utc = f.first_kickoff
                 AND (m.home_team_id = f.team_id OR m.away_team_id = f.team_id)
                JOIN bundesliga.elo_rating e
                  ON e.match_id = m.match_id
                 AND e.team_id = f.team_id
                JOIN bundesliga.dim_team t
                  ON t.team_id = f.team_id
                LEFT JOIN team_seasons p
                  ON p.team_id = f.team_id
                 AND p.season_start_year = f.season_start_year - 1
            )
            SELECT
                season_start_year,
                previous_league,
                COUNT(*) AS teams,
                ROUND(AVG(rating_before), 2) AS average_rating,
                ROUND(MIN(rating_before), 2) AS minimum_rating,
                ROUND(MAX(rating_before), 2) AS maximum_rating
            FROM ratings
            GROUP BY season_start_year, previous_league
            ORDER BY season_start_year, previous_league
        """)

        print("\n========== BL1 FIRST-MATCH RATINGS BY PREVIOUS LEAGUE ==========")
        for row in cur.fetchall():
            print(row)

finally:
    conn.close()
