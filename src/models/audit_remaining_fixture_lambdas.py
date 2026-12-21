import getpass
import math
import psycopg2

LEAGUE = "bl1"
SEASON = 2025
CUTOFF = 24

HOME_INTERCEPT = 0.34332455
HOME_ELO_COEF = 0.81657093

AWAY_INTERCEPT = 0.32276955
AWAY_ELO_COEF = -0.75314893

HOME_ADVANTAGE = 60.0
ELO_SCALE = 400.0

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

try:
    with conn.cursor() as cur:

        cur.execute("""
            WITH latest_elo AS (
                SELECT DISTINCT ON (e.team_id)
                    e.team_id,
                    e.rating_after
                FROM bundesliga.elo_rating e
                JOIN bundesliga.fact_match f
                  ON f.match_id = e.match_id
                WHERE f.league_shortcut = %s
                  AND f.season_start_year = %s
                  AND f.matchday <= %s
                ORDER BY
                    e.team_id,
                    f.matchday DESC,
                    f.kickoff_utc DESC,
                    f.match_id DESC
            )

            SELECT
                f.match_id,
                f.matchday,
                f.kickoff_utc,
                f.home_team_id,
                ht.team_name,
                he.rating_after AS home_elo,
                f.away_team_id,
                at.team_name,
                ae.rating_after AS away_elo,
                f.is_finished
            FROM bundesliga.fact_match f

            JOIN bundesliga.dim_team ht
              ON ht.team_id = f.home_team_id

            JOIN bundesliga.dim_team at
              ON at.team_id = f.away_team_id

            LEFT JOIN latest_elo he
              ON he.team_id = f.home_team_id

            LEFT JOIN latest_elo ae
              ON ae.team_id = f.away_team_id

            WHERE f.league_shortcut = %s
              AND f.season_start_year = %s
              AND f.matchday > %s

            ORDER BY
                f.matchday,
                f.kickoff_utc,
                f.match_id
        """, (
            LEAGUE, SEASON, CUTOFF,
            LEAGUE, SEASON, CUTOFF
        ))

        fixtures = cur.fetchall()

        print("\n========== FIXTURE-LEVEL POISSON PREDICTIONS ==========")
        print("League:", LEAGUE)
        print("Season:", SEASON)
        print("Cutoff matchday:", CUTOFF)
        print("Fixtures retrieved:", len(fixtures))

        missing_elo = 0
        finished_fixtures = 0
        duplicate_ids = len(fixtures) - len(
            set(row[0] for row in fixtures)
        )

        predictions = []

        for row in fixtures:
            (
                match_id,
                matchday,
                kickoff,
                home_id,
                home_name,
                home_elo,
                away_id,
                away_name,
                away_elo,
                is_finished
            ) = row

            if home_elo is None or away_elo is None:
                missing_elo += 1
                continue

            if is_finished:
                finished_fixtures += 1

            elo_difference = (
                float(home_elo) + HOME_ADVANTAGE - float(away_elo)
            ) / ELO_SCALE

            lambda_home = math.exp(
                HOME_INTERCEPT + HOME_ELO_COEF * elo_difference
            )

            lambda_away = math.exp(
                AWAY_INTERCEPT + AWAY_ELO_COEF * elo_difference
            )

            predictions.append((
                match_id,
                matchday,
                home_name,
                away_name,
                float(home_elo),
                float(away_elo),
                lambda_home,
                lambda_away
            ))

        print("Fixtures missing Elo:", missing_elo)
        print("Already finished future fixtures:", finished_fixtures)
        print("Duplicate match IDs:", duplicate_ids)

        print("\n========== PREDICTED GOALS ==========")

        print(
            f"{'MD':<5}{'Home Team':<30}{'Away Team':<30}"
            f"{'Home Elo':<12}{'Away Elo':<12}"
            f"{'Home λ':<12}{'Away λ':<12}"
        )

        for p in predictions:
            (
                match_id,
                md,
                home,
                away,
                home_elo,
                away_elo,
                lh,
                la
            ) = p

            print(
                f"{md:<5}{home[:28]:<30}{away[:28]:<30}"
                f"{home_elo:<12.2f}{away_elo:<12.2f}"
                f"{lh:<12.4f}{la:<12.4f}"
            )

        if predictions:
            home_lambdas = [p[6] for p in predictions]
            away_lambdas = [p[7] for p in predictions]

            print("\n========== LAMBDA DISTRIBUTION AUDIT ==========")

            print("Home lambda minimum:", min(home_lambdas))
            print("Home lambda maximum:", max(home_lambdas))
            print("Home lambda average:", sum(home_lambdas) / len(home_lambdas))

            print("Away lambda minimum:", min(away_lambdas))
            print("Away lambda maximum:", max(away_lambdas))
            print("Away lambda average:", sum(away_lambdas) / len(away_lambdas))

        print("\n========== FINAL VALIDATION ==========")

        checks = {
            "Exactly 90 fixtures": len(fixtures) == 90,
            "No missing Elo": missing_elo == 0,
            "No already finished fixtures": finished_fixtures == 0,
            "No duplicate match IDs": duplicate_ids == 0,
            "All fixtures predicted": len(predictions) == len(fixtures),
            "All lambdas finite and positive": all(
                math.isfinite(p[6]) and math.isfinite(p[7])
                and p[6] > 0 and p[7] > 0
                for p in predictions
            )
        }

        for name, passed in checks.items():
            print(f"{name}: {'PASS' if passed else 'FAIL'}")

        print(
            "\nOVERALL:",
            "PASS" if all(checks.values()) else "FAIL"
        )

finally:
    conn.close()
