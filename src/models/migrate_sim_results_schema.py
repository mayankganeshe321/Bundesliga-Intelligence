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
    conn.autocommit = False

    with conn.cursor() as cur:

        # Final safety check
        cur.execute("""
            SELECT COUNT(*)
            FROM bundesliga.sim_results
        """)

        existing_rows = cur.fetchone()[0]

        if existing_rows != 0:
            raise RuntimeError(
                f"Migration stopped: sim_results contains {existing_rows} rows."
            )

        # Replace empty legacy table with PDF-compliant structure
        cur.execute("""
            DROP TABLE bundesliga.sim_results;

            CREATE TABLE bundesliga.sim_results (

                league_shortcut VARCHAR(10) NOT NULL,

                season_start_year SMALLINT NOT NULL,

                as_of_matchday SMALLINT NOT NULL,

                team_id INT NOT NULL,

                expected_points NUMERIC(5,1) NOT NULL,

                p_title NUMERIC(5,4) NOT NULL,

                p_top4 NUMERIC(5,4) NOT NULL,

                p_relegation NUMERIC(5,4) NOT NULL,

                n_sims INT NOT NULL,

                run_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

                CONSTRAINT sim_results_pkey
                    PRIMARY KEY (
                        league_shortcut,
                        season_start_year,
                        as_of_matchday,
                        team_id
                    ),

                CONSTRAINT sim_results_league_shortcut_fkey
                    FOREIGN KEY (league_shortcut)
                    REFERENCES bundesliga.dim_league(league_shortcut),

                CONSTRAINT sim_results_team_id_fkey
                    FOREIGN KEY (team_id)
                    REFERENCES bundesliga.dim_team(team_id),

                CONSTRAINT chk_sim_results_probabilities
                    CHECK (
                        p_title BETWEEN 0 AND 1
                        AND p_top4 BETWEEN 0 AND 1
                        AND p_relegation BETWEEN 0 AND 1
                    ),

                CONSTRAINT chk_sim_results_n_sims
                    CHECK (n_sims > 0),

                CONSTRAINT chk_sim_results_matchday
                    CHECK (as_of_matchday > 0)

            );

            CREATE INDEX idx_simulation_season
            ON bundesliga.sim_results (
                league_shortcut,
                season_start_year
            );
        """)

    conn.commit()

    print("\n========== MIGRATION SUCCESS ==========")
    print("Legacy empty table replaced.")
    print("PDF-compliant sim_results table created.")
    print("Composite primary key created.")
    print("Foreign keys created.")
    print("Probability and simulation checks created.")
    print("Season index created.")

except Exception as error:

    conn.rollback()

    print("\nMIGRATION FAILED.")
    print("Transaction rolled back.")
    print("Error:", error)

    raise

finally:
    conn.close()
