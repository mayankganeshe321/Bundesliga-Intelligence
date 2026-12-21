import getpass
import psycopg2

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

try:
    with conn.cursor() as cur:

        print("\n========== STORED MONTE CARLO RESULTS ==========")

        cur.execute("""
            SELECT
                t.team_name,
                s.team_id,
                s.expected_points,
                s.p_title,
                s.p_top4,
                s.p_relegation,
                s.n_sims,
                s.run_at
            FROM bundesliga.sim_results s
            JOIN bundesliga.dim_team t
              ON t.team_id = s.team_id
            WHERE s.league_shortcut = 'bl1'
              AND s.season_start_year = 2025
              AND s.as_of_matchday = 24
            ORDER BY s.p_title DESC, s.expected_points DESC
        """)

        rows = cur.fetchall()

        for row in rows:
            print(row)

        print("\n========== INDEPENDENT VALIDATION ==========")

        cur.execute("""
            SELECT
                COUNT(*) AS team_records,
                COUNT(DISTINCT team_id) AS distinct_teams,
                MIN(n_sims) AS min_simulations,
                MAX(n_sims) AS max_simulations,
                SUM(p_title) AS title_probability_sum,
                SUM(p_top4) AS top4_probability_sum,
                SUM(p_relegation) AS relegation_probability_sum,
                COUNT(*) FILTER (
                    WHERE expected_points IS NULL
                       OR p_title IS NULL
                       OR p_top4 IS NULL
                       OR p_relegation IS NULL
                ) AS null_results
            FROM bundesliga.sim_results
            WHERE league_shortcut = 'bl1'
              AND season_start_year = 2025
              AND as_of_matchday = 24
        """)

        print(cur.fetchone())

finally:
    conn.close()

print("\nDATABASE PERSISTENCE AUDIT COMPLETED.")
