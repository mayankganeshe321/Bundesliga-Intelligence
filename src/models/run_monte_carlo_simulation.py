import getpass
import psycopg2
import numpy as np

LEAGUE = "bl1"
SEASON = 2025
CUTOFF = 24
N_SIMS = 10_000
RANDOM_SEED = 42

HOME_INTERCEPT = 0.34332455
HOME_ELO_COEF = 0.81657093
AWAY_INTERCEPT = 0.32276955
AWAY_ELO_COEF = -0.75314893

HOME_ADVANTAGE = 60.0
ELO_SCALE = 400.0

password = getpass.getpass("PostgreSQL password: ")

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=password
)

try:
    with conn.cursor() as cur:

        # ==================================================
        # 1. TEAM STANDINGS AT CUTOFF
        # ==================================================

        cur.execute("""
            WITH season_teams AS (
                SELECT home_team_id AS team_id
                FROM bundesliga.fact_match
                WHERE league_shortcut = %s
                  AND season_start_year = %s

                UNION

                SELECT away_team_id AS team_id
                FROM bundesliga.fact_match
                WHERE league_shortcut = %s
                  AND season_start_year = %s
            ),

            team_results AS (
                SELECT
                    team_id,
                    SUM(points) AS points,
                    SUM(goals_for) AS gf,
                    SUM(goals_against) AS ga
                FROM (
                    SELECT
                        home_team_id AS team_id,
                        CASE
                            WHEN home_goals_ft > away_goals_ft THEN 3
                            WHEN home_goals_ft = away_goals_ft THEN 1
                            ELSE 0
                        END AS points,
                        home_goals_ft AS goals_for,
                        away_goals_ft AS goals_against
                    FROM bundesliga.fact_match
                    WHERE league_shortcut = %s
                      AND season_start_year = %s
                      AND matchday <= %s
                      AND is_finished = TRUE

                    UNION ALL

                    SELECT
                        away_team_id AS team_id,
                        CASE
                            WHEN away_goals_ft > home_goals_ft THEN 3
                            WHEN away_goals_ft = home_goals_ft THEN 1
                            ELSE 0
                        END AS points,
                        away_goals_ft AS goals_for,
                        home_goals_ft AS goals_against
                    FROM bundesliga.fact_match
                    WHERE league_shortcut = %s
                      AND season_start_year = %s
                      AND matchday <= %s
                      AND is_finished = TRUE
                ) results
                GROUP BY team_id
            ),

            latest_elo AS (
                SELECT DISTINCT ON (e.team_id)
                    e.team_id,
                    e.rating_after
                FROM bundesliga.elo_rating e
                JOIN bundesliga.fact_match f
                  ON f.match_id = e.match_id
                WHERE f.league_shortcut = %s
                  AND f.season_start_year = %s
                  AND f.matchday <= %s
                  AND f.is_finished = TRUE
                ORDER BY
                    e.team_id,
                    f.matchday DESC,
                    f.kickoff_utc DESC,
                    f.match_id DESC
            )

            SELECT
                t.team_id,
                t.team_name,
                COALESCE(r.points, 0),
                COALESCE(r.gf, 0),
                COALESCE(r.ga, 0),
                le.rating_after
            FROM season_teams st
            JOIN bundesliga.dim_team t
              ON t.team_id = st.team_id
            LEFT JOIN team_results r
              ON r.team_id = st.team_id
            LEFT JOIN latest_elo le
              ON le.team_id = st.team_id
            ORDER BY t.team_id
        """, (
            LEAGUE, SEASON,
            LEAGUE, SEASON,
            LEAGUE, SEASON, CUTOFF,
            LEAGUE, SEASON, CUTOFF,
            LEAGUE, SEASON, CUTOFF
        ))

        team_rows = cur.fetchall()

        if len(team_rows) != 18:
            raise ValueError(
                f"Expected 18 teams, found {len(team_rows)}"
            )

        team_ids = np.array(
            [r[0] for r in team_rows], dtype=int
        )

        team_names = [r[1] for r in team_rows]

        starting_points = np.array(
            [r[2] for r in team_rows], dtype=float
        )

        starting_gf = np.array(
            [r[3] for r in team_rows], dtype=float
        )

        starting_ga = np.array(
            [r[4] for r in team_rows], dtype=float
        )

        team_elos = np.array(
            [
                float(r[5]) if r[5] is not None else np.nan
                for r in team_rows
            ],
            dtype=float
        )

        if not np.all(np.isfinite(team_elos)):
            raise ValueError("Missing or invalid cutoff Elo detected.")

        team_index = {
            team_id: i
            for i, team_id in enumerate(team_ids)
        }

        # ==================================================
        # 2. REMAINING FIXTURES
        # ==================================================

        cur.execute("""
            SELECT
                match_id,
                matchday,
                home_team_id,
                away_team_id
            FROM bundesliga.fact_match
            WHERE league_shortcut = %s
              AND season_start_year = %s
              AND matchday > %s
            ORDER BY matchday, kickoff_utc, match_id
        """, (LEAGUE, SEASON, CUTOFF))

        fixture_rows = cur.fetchall()

        if len(fixture_rows) != 90:
            raise ValueError(
                f"Expected 90 fixtures, found {len(fixture_rows)}"
            )

        fixture_ids = [r[0] for r in fixture_rows]

        if len(set(fixture_ids)) != 90:
            raise ValueError("Duplicate fixture IDs detected.")

        home_indices = np.array(
            [team_index[r[2]] for r in fixture_rows],
            dtype=int
        )

        away_indices = np.array(
            [team_index[r[3]] for r in fixture_rows],
            dtype=int
        )

        appearances = np.bincount(
            np.concatenate([home_indices, away_indices]),
            minlength=18
        )

        if not np.all(appearances == 10):
            raise ValueError(
                f"Unexpected fixture counts: {appearances}"
            )

        # ==================================================
        # 3. POISSON FIXTURE LAMBDAS
        # ==================================================

        elo_difference = (
            team_elos[home_indices]
            + HOME_ADVANTAGE
            - team_elos[away_indices]
        ) / ELO_SCALE

        lambda_home = np.exp(
            HOME_INTERCEPT + HOME_ELO_COEF * elo_difference
        )

        lambda_away = np.exp(
            AWAY_INTERCEPT + AWAY_ELO_COEF * elo_difference
        )

        if not (
            np.all(np.isfinite(lambda_home))
            and np.all(np.isfinite(lambda_away))
            and np.all(lambda_home > 0)
            and np.all(lambda_away > 0)
        ):
            raise ValueError("Invalid Poisson lambda detected.")

        # ==================================================
        # 4. MONTE CARLO SIMULATION
        # ==================================================

        rng = np.random.default_rng(RANDOM_SEED)

        simulated_home_goals = rng.poisson(
            lambda_home,
            size=(N_SIMS, len(fixture_rows))
        )

        simulated_away_goals = rng.poisson(
            lambda_away,
            size=(N_SIMS, len(fixture_rows))
        )

        final_points = np.tile(
            starting_points, (N_SIMS, 1)
        )

        final_gf = np.tile(
            starting_gf, (N_SIMS, 1)
        )

        final_ga = np.tile(
            starting_ga, (N_SIMS, 1)
        )

        # Vectorised across simulations.
        # Loop only across 90 fixtures.

        for j in range(len(fixture_rows)):

            hg = simulated_home_goals[:, j]
            ag = simulated_away_goals[:, j]

            hi = home_indices[j]
            ai = away_indices[j]

            home_pts = np.where(
                hg > ag, 3,
                np.where(hg == ag, 1, 0)
            )

            away_pts = np.where(
                ag > hg, 3,
                np.where(ag == hg, 1, 0)
            )

            final_points[:, hi] += home_pts
            final_points[:, ai] += away_pts

            final_gf[:, hi] += hg
            final_gf[:, ai] += ag

            final_ga[:, hi] += ag
            final_ga[:, ai] += hg

        # ==================================================
        # 5. FINAL TABLE RANKING
        # ==================================================

        final_gd = final_gf - final_ga

        order = np.lexsort(
            (-final_gf, -final_gd, -final_points),
            axis=1
        )

        ranks = np.empty_like(order)

        ranks[
            np.arange(N_SIMS)[:, None],
            order
        ] = np.arange(1, 19)

        # ==================================================
        # 6. AGGREGATE RESULTS
        # ==================================================

        expected_points = final_points.mean(axis=0)

        title_probability = (
            ranks == 1
        ).mean(axis=0)

        top4_probability = (
            ranks <= 4
        ).mean(axis=0)

        relegation_probability = (
            ranks >= 16
        ).mean(axis=0)

        expected_position = ranks.mean(axis=0)

        # ==================================================
        # 7. DISPLAY RESULTS
        # ==================================================

        print("\n========== MONTE CARLO SIMULATION ==========")
        print("League:", LEAGUE)
        print("Season:", SEASON)
        print("Cutoff matchday:", CUTOFF)
        print("Teams:", len(team_ids))
        print("Remaining fixtures:", len(fixture_rows))
        print("Simulations:", N_SIMS)
        print("Random seed:", RANDOM_SEED)

        print("\n========== SIMULATION RESULTS ==========")

        print(
            f"{'Team':<34}"
            f"{'Exp Pts':>10}"
            f"{'Avg Pos':>10}"
            f"{'Title %':>10}"
            f"{'Top4 %':>10}"
            f"{'Bottom3 %':>12}"
        )

        for i in np.argsort(-title_probability):

            print(
                f"{team_names[i][:32]:<34}"
                f"{expected_points[i]:>10.2f}"
                f"{expected_position[i]:>10.2f}"
                f"{title_probability[i] * 100:>9.2f}%"
                f"{top4_probability[i] * 100:>9.2f}%"
                f"{relegation_probability[i] * 100:>11.2f}%"
            )

        # ==================================================
        # 8. SIMULATION VALIDATION
        # ==================================================

        print("\n========== SIMULATION VALIDATION ==========")

        checks = {
            "18 teams": len(team_ids) == 18,
            "90 remaining fixtures": len(fixture_rows) == 90,
            "10 fixtures per team": np.all(appearances == 10),
            "10,000 simulations": final_points.shape[0] == N_SIMS,
            "All final points finite": np.all(
                np.isfinite(final_points)
            ),
            "All probabilities between 0 and 1": (
                np.all((title_probability >= 0) & (title_probability <= 1))
                and np.all((top4_probability >= 0) & (top4_probability <= 1))
                and np.all((relegation_probability >= 0) & (relegation_probability <= 1))
            ),
            "Expected points finite": np.all(
                np.isfinite(expected_points)
            ),
            "Title probabilities sum to 1": np.isclose(
                title_probability.sum(), 1.0
            ),
            "Top 4 probabilities sum to 4": np.isclose(
                top4_probability.sum(), 4.0
            ),
            "Bottom 3 probabilities sum to 3": np.isclose(
                relegation_probability.sum(), 3.0
            )
        }

        for name, passed in checks.items():
            print(f"{name}: {'PASS' if passed else 'FAIL'}")

        if not all(checks.values()):
            raise RuntimeError(
                "Simulation validation failed. Database write cancelled."
            )

        # ==================================================
        # 9. PREPARE DATABASE RECORDS
        # ==================================================

        records = [
            (
                LEAGUE,
                SEASON,
                CUTOFF,
                int(team_ids[i]),
                float(expected_points[i]),
                float(title_probability[i]),
                float(top4_probability[i]),
                float(relegation_probability[i]),
                N_SIMS
            )
            for i in range(len(team_ids))
        ]

        if len(records) != 18:
            raise ValueError("Expected exactly 18 database records.")

        # ==================================================
        # 10. UPSERT SIMULATION RESULTS
        # ==================================================

        print("\n========== DATABASE PERSISTENCE ==========")

        cur.executemany("""
            INSERT INTO bundesliga.sim_results (
                league_shortcut,
                season_start_year,
                as_of_matchday,
                team_id,
                expected_points,
                p_title,
                p_top4,
                p_relegation,
                n_sims
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)

            ON CONFLICT (
                league_shortcut,
                season_start_year,
                as_of_matchday,
                team_id
            )

            DO UPDATE SET
                expected_points = EXCLUDED.expected_points,
                p_title = EXCLUDED.p_title,
                p_top4 = EXCLUDED.p_top4,
                p_relegation = EXCLUDED.p_relegation,
                n_sims = EXCLUDED.n_sims,
                run_at = CURRENT_TIMESTAMP
        """, records)

        # Verify stored records before commit.

        cur.execute("""
            SELECT
                COUNT(*),
                MIN(n_sims),
                MAX(n_sims),
                SUM(p_title),
                SUM(p_top4),
                SUM(p_relegation)
            FROM bundesliga.sim_results
            WHERE league_shortcut = %s
              AND season_start_year = %s
              AND as_of_matchday = %s
        """, (LEAGUE, SEASON, CUTOFF))

        stored = cur.fetchone()

        stored_count = stored[0]

        if stored_count != 18:
            raise RuntimeError(
                f"Expected 18 stored rows, found {stored_count}"
            )

        if stored[1] != N_SIMS or stored[2] != N_SIMS:
            raise RuntimeError("Stored simulation count mismatch.")

        # NUMERIC(5,4) rounds probabilities to four decimal places.
        # Therefore allow a small rounding tolerance.

        if not np.isclose(float(stored[3]), 1.0, atol=0.001):
            raise RuntimeError("Stored title probability sum mismatch.")

        if not np.isclose(float(stored[4]), 4.0, atol=0.001):
            raise RuntimeError("Stored top-four probability sum mismatch.")

        if not np.isclose(float(stored[5]), 3.0, atol=0.001):
            raise RuntimeError("Stored relegation probability sum mismatch.")

        # ==================================================
        # 11. COMMIT
        # ==================================================

        conn.commit()

        print("League:", LEAGUE)
        print("Season:", SEASON)
        print("Cutoff matchday:", CUTOFF)
        print("Stored team records:", stored_count)
        print("Simulations per team:", N_SIMS)
        print("Title probability sum:", stored[3])
        print("Top 4 probability sum:", stored[4])
        print("Bottom 3 probability sum:", stored[5])

        print("\nDATABASE TRANSACTION: COMMITTED")
        print("MONTE CARLO PERSISTENCE: SUCCESS")

except Exception as error:

    conn.rollback()

    print("\n========== EXECUTION FAILED ==========")
    print("Transaction rolled back.")
    print("Error:", error)

    raise

finally:
    conn.close()
