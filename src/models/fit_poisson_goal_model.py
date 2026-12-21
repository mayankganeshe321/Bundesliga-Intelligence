import getpass
import numpy as np
import psycopg2


HOME_ADVANTAGE = 60.0
ELO_SCALE = 400.0
TRAIN_START = 2010
TRAIN_END = 2018
TEST_START = 2019
TEST_END = 2025


def poisson_log_likelihood(X, y, beta):
    eta = np.clip(X @ beta, -20, 20)
    mu = np.exp(eta)
    return np.sum(y * eta - mu)


def fit_poisson_irls(X, y, max_iter=1000, tolerance=1e-9):
    beta = np.zeros(X.shape[1], dtype=float)
    beta[0] = np.log(y.mean())

    current_ll = poisson_log_likelihood(X, y, beta)

    for iteration in range(max_iter):
        eta = np.clip(X @ beta, -20, 20)
        mu = np.exp(eta)

        gradient = X.T @ (y - mu)
        hessian = X.T @ (mu[:, None] * X)

        step = np.linalg.solve(hessian, gradient)

        # Backtracking prevents an unstable Newton update.
        scale = 1.0

        while scale > 1e-8:
            candidate = beta + scale * step
            candidate_ll = poisson_log_likelihood(X, y, candidate)

            if candidate_ll >= current_ll:
                break

            scale *= 0.5

        if scale <= 1e-8:
            break

        beta = candidate
        current_ll = candidate_ll

        if np.max(np.abs(scale * step)) < tolerance:
            return beta, iteration + 1, True

    return beta, iteration + 1, False


def poisson_metrics(actual, predicted):
    predicted = np.maximum(predicted, 1e-10)

    mae = np.mean(np.abs(actual - predicted))
    rmse = np.sqrt(np.mean((actual - predicted) ** 2))

    terms = np.zeros_like(actual, dtype=float)
    positive = actual > 0

    terms[positive] = (
        actual[positive] *
        np.log(actual[positive] / predicted[positive])
    )

    deviance = 2 * np.mean(
        terms - actual + predicted
    )

    return mae, rmse, deviance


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
                f.season_start_year,
                f.home_goals_ft,
                f.away_goals_ft,
                eh.rating_before,
                ea.rating_before
            FROM bundesliga.fact_match f
            JOIN bundesliga.elo_rating eh
              ON eh.match_id = f.match_id
             AND eh.team_id = f.home_team_id
            JOIN bundesliga.elo_rating ea
              ON ea.match_id = f.match_id
             AND ea.team_id = f.away_team_id
            WHERE f.league_shortcut = 'bl1'
              AND f.season_start_year BETWEEN 2010 AND 2025
              AND f.is_finished IS TRUE
            ORDER BY f.kickoff_utc, f.match_id
        """)

        rows = cur.fetchall()

    data = np.asarray(rows, dtype=float)

    seasons = data[:, 0]
    home_goals = data[:, 1]
    away_goals = data[:, 2]
    home_elo = data[:, 3]
    away_elo = data[:, 4]

    adjusted_elo = (
        home_elo + HOME_ADVANTAGE - away_elo
    ) / ELO_SCALE

    X = np.column_stack([
        np.ones(len(data)),
        adjusted_elo
    ])

    train_mask = (
        (seasons >= TRAIN_START) &
        (seasons <= TRAIN_END)
    )

    test_mask = (
        (seasons >= TEST_START) &
        (seasons <= TEST_END)
    )

    X_train = X[train_mask]
    X_test = X[test_mask]

    yh_train = home_goals[train_mask]
    ya_train = away_goals[train_mask]

    yh_test = home_goals[test_mask]
    ya_test = away_goals[test_mask]

    if len(X_train) != 2754:
        raise RuntimeError("Unexpected training row count.")

    if len(X_test) != 2142:
        raise RuntimeError("Unexpected test row count.")

    print("\n========== POISSON MODEL FIT ==========")

    beta_home, it_h, conv_h = fit_poisson_irls(
        X_train, yh_train
    )

    beta_away, it_a, conv_a = fit_poisson_irls(
        X_train, ya_train
    )

    print("Training matches:", len(X_train))
    print("Testing matches:", len(X_test))

    print("\nHOME GOALS MODEL")
    print("Intercept:", f"{beta_home[0]:.8f}")
    print("Elo coefficient:", f"{beta_home[1]:.8f}")
    print("Iterations:", it_h)
    print("Converged:", conv_h)

    print("\nAWAY GOALS MODEL")
    print("Intercept:", f"{beta_away[0]:.8f}")
    print("Elo coefficient:", f"{beta_away[1]:.8f}")
    print("Iterations:", it_a)
    print("Converged:", conv_a)

    home_pred = np.exp(
        np.clip(X_test @ beta_home, -20, 20)
    )

    away_pred = np.exp(
        np.clip(X_test @ beta_away, -20, 20)
    )

    home_baseline = np.full(
        len(yh_test), yh_train.mean()
    )

    away_baseline = np.full(
        len(ya_test), ya_train.mean()
    )

    print("\n========== HOLDOUT TEST: HOME GOALS ==========")

    for name, prediction in [
        ("Elo-Poisson", home_pred),
        ("Training-average baseline", home_baseline)
    ]:
        mae, rmse, deviance = poisson_metrics(
            yh_test, prediction
        )

        print(f"\n{name}")
        print(f"Mean prediction: {prediction.mean():.4f}")
        print(f"MAE: {mae:.6f}")
        print(f"RMSE: {rmse:.6f}")
        print(f"Mean Poisson deviance: {deviance:.6f}")

    print("\n========== HOLDOUT TEST: AWAY GOALS ==========")

    for name, prediction in [
        ("Elo-Poisson", away_pred),
        ("Training-average baseline", away_baseline)
    ]:
        mae, rmse, deviance = poisson_metrics(
            ya_test, prediction
        )

        print(f"\n{name}")
        print(f"Mean prediction: {prediction.mean():.4f}")
        print(f"MAE: {mae:.6f}")
        print(f"RMSE: {rmse:.6f}")
        print(f"Mean Poisson deviance: {deviance:.6f}")

    print("\n========== MODEL SANITY CHECK ==========")
    print("Home coefficient positive:", beta_home[1] > 0)
    print("Away coefficient negative:", beta_away[1] < 0)
    print("All predicted means finite:",
          np.isfinite(home_pred).all() and
          np.isfinite(away_pred).all())
    print("Minimum home lambda:", f"{home_pred.min():.6f}")
    print("Maximum home lambda:", f"{home_pred.max():.6f}")
    print("Minimum away lambda:", f"{away_pred.min():.6f}")
    print("Maximum away lambda:", f"{away_pred.max():.6f}")

finally:
    conn.close()
