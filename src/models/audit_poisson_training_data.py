import getpass
import numpy as np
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

        cur.execute("""
            SELECT
                f.match_id,
                f.season_start_year,
                f.kickoff_utc,
                f.home_goals_ft,
                f.away_goals_ft,
                eh.rating_before AS home_elo,
                ea.rating_before AS away_elo
            FROM bundesliga.fact_match f
            JOIN bundesliga.elo_rating eh
              ON eh.match_id = f.match_id
             AND eh.team_id = f.home_team_id
            JOIN bundesliga.elo_rating ea
              ON ea.match_id = f.match_id
             AND ea.team_id = f.away_team_id
            WHERE f.league_shortcut = 'bl1'
              AND f.season_start_year BETWEEN 2010 AND 2018
              AND f.is_finished IS TRUE
            ORDER BY f.kickoff_utc, f.match_id
        """)

        rows = cur.fetchall()

        print("\n========== BL1 POISSON TRAINING DATA AUDIT ==========")

        print("Training matches retrieved:", len(rows))

        if not rows:
            raise RuntimeError("No training data found.")

        data = np.asarray(
            [
                [
                    float(r[3]),
                    float(r[4]),
                    float(r[5]),
                    float(r[6])
                ]
                for r in rows
            ],
            dtype=float
        )

        home_goals = data[:, 0]
        away_goals = data[:, 1]
        home_elo = data[:, 2]
        away_elo = data[:, 3]

        elo_diff = (home_elo + 60.0 - away_elo) / 400.0

        print("Expected matches:", 2754)
        print("Actual matches:", len(data))
        print("Missing numeric values:", np.isnan(data).sum())
        print("Negative goal values:", np.sum(data[:, :2] < 0))
        print("Missing/invalid Elo:", np.sum(~np.isfinite(data[:, 2:])))
        print("Unique seasons:", len(set(r[1] for r in rows)))

        print("\n========== GOAL DISTRIBUTIONS ==========")

        print(f"Average home goals: {home_goals.mean():.4f}")
        print(f"Average away goals: {away_goals.mean():.4f}")
        print(f"Average total goals: {(home_goals + away_goals).mean():.4f}")

        print(f"Home goals variance: {home_goals.var():.4f}")
        print(f"Away goals variance: {away_goals.var():.4f}")

        print("\n========== ELO RELATIONSHIP ==========")

        print(f"Average adjusted Elo difference: {elo_diff.mean():.4f}")
        print(f"Std adjusted Elo difference: {elo_diff.std():.4f}")

        print(
            "Correlation: Elo difference vs home goals:",
            f"{np.corrcoef(elo_diff, home_goals)[0, 1]:.4f}"
        )

        print(
            "Correlation: Elo difference vs away goals:",
            f"{np.corrcoef(elo_diff, away_goals)[0, 1]:.4f}"
        )

        print("\n========== SEASON COVERAGE ==========")

        for season in sorted(set(r[1] for r in rows)):
            count = sum(1 for r in rows if r[1] == season)
            print(f"{season}: {count} matches")

        print("\nREAD-ONLY AUDIT COMPLETED.")

finally:
    conn.close()
