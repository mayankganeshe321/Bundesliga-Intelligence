"""Three-outcome Elo backtest, honest train/test split and calibration."""

from collections import defaultdict

import numpy as np
import pandas as pd

from src.models.ratings import (
    ELO_SCALE,
    TEST_END,
    TEST_START,
    TRAIN_END,
    TRAIN_START,
    side_rating_before,
)


def actual_outcome(home_goals, away_goals):
    """Return 0 = home win, 1 = draw, 2 = away win."""
    if home_goals > away_goals:
        return 0
    if home_goals == away_goals:
        return 1
    return 2


def davidson_probabilities(rating_difference, nu):
    """Three-outcome probabilities from Elo difference and Davidson draw nu."""
    q = np.power(10.0, rating_difference / ELO_SCALE)
    sqrt_q = np.sqrt(q)
    denominator = q + 1.0 + nu * sqrt_q
    return np.column_stack((q / denominator, nu * sqrt_q / denominator,
                            1.0 / denominator))


def fit_draw_parameter(rating_difference, actual):
    """Fit the Davidson draw parameter by minimising log loss on training data."""
    candidates = np.geomspace(0.05, 5.0, 1500)
    rows = np.arange(len(actual))
    best_nu, best_loss = 1.0, float("inf")
    for nu in candidates:
        probs = davidson_probabilities(rating_difference, nu)
        loss = -np.mean(np.log(np.clip(probs[rows, actual], 1e-15, 1.0)))
        if loss < best_loss:
            best_nu, best_loss = float(nu), float(loss)
    return best_nu, best_loss


def multiclass_brier(actual, probabilities):
    """Sum of squared errors across the three outcome classes."""
    return float(np.mean(np.sum(
        (probabilities - np.eye(3)[actual]) ** 2, axis=1
    )))


def multiclass_log_loss(actual, probabilities):
    selected = probabilities[np.arange(len(actual)), actual]
    return float(-np.mean(np.log(np.clip(selected, 1e-15, 1.0))))


def multiclass_accuracy(actual, probabilities):
    return float(np.mean(np.argmax(probabilities, axis=1) == actual))


def historical_baseline(data):
    """Expanding historical H/D/A frequencies using only strictly earlier kickoffs."""
    counts = defaultdict(lambda: np.zeros(3, dtype=float))
    predictions = {}
    for _, batch in data.groupby("kickoff_utc", sort=True):
        for row in batch.itertuples(index=False):
            league_counts = counts[row.league_shortcut]
            if league_counts.sum() == 0:
                predictions[row.match_id] = np.full(3, 1 / 3)
            else:
                predictions[row.match_id] = league_counts / league_counts.sum()
        for row in batch.itertuples(index=False):
            counts[row.league_shortcut][row.actual] += 1
    return predictions


def calibration_table(actual, probabilities, model_name):
    """Ten equal-width probability bins for each of the three outcomes."""
    outcomes = ["HOME_WIN", "DRAW", "AWAY_WIN"]
    edges = np.linspace(0.0, 1.0, 11)
    rows = []
    for idx, outcome in enumerate(outcomes):
        predicted = probabilities[:, idx]
        observed = (actual == idx).astype(float)
        bin_ids = np.digitize(predicted, edges[1:-1], right=False)
        for bin_id in range(10):
            mask = bin_ids == bin_id
            if not np.any(mask):
                continue
            mean_p = float(predicted[mask].mean())
            obs_f = float(observed[mask].mean())
            rows.append({
                "model_name": model_name,
                "outcome": outcome,
                "probability_bin": f"{edges[bin_id]:.1f}-{edges[bin_id+1]:.1f}",
                "matches": int(mask.sum()),
                "mean_predicted_prob": mean_p,
                "observed_frequency": obs_f,
                "absolute_gap": abs(mean_p - obs_f),
            })
    return rows


def _rolling_form_features(data):
    """Leakage-free rolling form (last 5 matches) per team, shifted by 1 match."""
    rows = []
    for row in data.itertuples(index=False):
        rows.append({
            "match_id": row.match_id, "kickoff_utc": row.kickoff_utc,
            "match_order": row.match_id, "team": row.home_team_id,
            "gf": row.home_goals_ft, "ga": row.away_goals_ft,
            "pts": 3 if row.home_goals_ft > row.away_goals_ft else (1 if row.home_goals_ft == row.away_goals_ft else 0),
            "is_home": 1,
        })
        rows.append({
            "match_id": row.match_id, "kickoff_utc": row.kickoff_utc,
            "match_order": row.match_id, "team": row.away_team_id,
            "gf": row.away_goals_ft, "ga": row.home_goals_ft,
            "pts": 3 if row.away_goals_ft > row.home_goals_ft else (1 if row.home_goals_ft == row.away_goals_ft else 0),
            "is_home": 0,
        })
    tm = pd.DataFrame(rows).sort_values(["team", "kickoff_utc", "match_order"], kind="mergesort")
    grouped = tm.groupby("team", sort=False)
    for col, src in [("form_pts5", "pts"), ("form_gf5", "gf"), ("form_ga5", "ga")]:
        tm[col] = grouped[src].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    home = tm[tm["is_home"] == 1].rename(columns={"team": "home_team_id"})[
        ["match_id", "home_team_id", "form_pts5", "form_gf5", "form_ga5"]
    ].rename(columns={"form_pts5": "h_pts5", "form_gf5": "h_gf5", "form_ga5": "h_ga5"})
    away = tm[tm["is_home"] == 0].rename(columns={"team": "away_team_id"})[
        ["match_id", "away_team_id", "form_pts5", "form_gf5", "form_ga5"]
    ].rename(columns={"form_pts5": "a_pts5", "form_gf5": "a_gf5", "form_ga5": "a_ga5"})
    out = data.merge(home, on=["match_id", "home_team_id"], how="left")
    out = out.merge(away, on=["match_id", "away_team_id"], how="left")
    for col in ["h_pts5", "h_gf5", "h_ga5", "a_pts5", "a_gf5", "a_ga5"]:
        out[col] = out[col].fillna(out[col].median())
    return out


def _softmax(z):
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def fit_stacked_model(data, feature_cols):
    """Train multinomial logistic stack on TRAIN only; return probs for all rows."""
    train = data[data["season_start_year"].between(TRAIN_START, TRAIN_END)]
    Xtr = train[feature_cols].to_numpy(dtype=float)
    ytr = train["actual"].to_numpy(dtype=int)
    Xall = data[feature_cols].to_numpy(dtype=float)
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    sd[sd == 0] = 1.0
    Xtr = (Xtr - mu) / sd
    Xall = (Xall - mu) / sd
    Xtr = np.hstack([np.ones((len(Xtr), 1)), Xtr])
    Xall = np.hstack([np.ones((len(Xall), 1)), Xall])
    W = np.zeros((Xtr.shape[1], 3), dtype=float)
    Y = np.eye(3)[ytr]
    for _ in range(5000):
        P = _softmax(Xtr @ W)
        grad = Xtr.T @ (P - Y) / len(Xtr) + 0.001 * W
        W -= 0.1 * grad
    return _softmax(Xall @ W), {"stack_mu": mu.tolist(), "stack_sd": sd.tolist()}


def build_backtest(matches, elo, home_advantage):
    """Fit on 2010-2018 and evaluate untouched 2019-2025 seasons.

    Returns (predictions_df, metrics_df, calibration_df, params_dict).
    """
    data = matches.loc[
        matches["is_finished"].astype(bool)
        & matches["home_goals_ft"].notna()
        & matches["away_goals_ft"].notna()
    ].copy()
    data["kickoff_utc"] = pd.to_datetime(data["kickoff_utc"], utc=True)
    data = data.sort_values(["kickoff_utc", "match_id"], kind="mergesort")
    data["actual"] = [
        actual_outcome(h, a)
        for h, a in zip(data["home_goals_ft"], data["away_goals_ft"])
    ]

    data["home_rating"] = side_rating_before(elo, data, "home")
    data["away_rating"] = side_rating_before(elo, data, "away")

    data["rating_difference"] = (
        data["home_rating"] + home_advantage - data["away_rating"]
    )

    train = data[data["season_start_year"].between(TRAIN_START, TRAIN_END)]
    test = data[data["season_start_year"].between(TEST_START, TEST_END)]

    nu, _ = fit_draw_parameter(
        train["rating_difference"].to_numpy(dtype=float),
        train["actual"].to_numpy(dtype=int),
    )

    elo_probs = davidson_probabilities(
        data["rating_difference"].to_numpy(dtype=float), nu
    )
    data["elo_home_probability"] = elo_probs[:, 0]
    data["elo_draw_probability"] = elo_probs[:, 1]
    data["elo_away_probability"] = elo_probs[:, 2]

    baseline_lookup = historical_baseline(data)
    baseline = np.vstack([
        baseline_lookup[match_id] for match_id in data["match_id"]
    ])
    data["baseline_home_probability"] = baseline[:, 0]
    data["baseline_draw_probability"] = baseline[:, 1]
    data["baseline_away_probability"] = baseline[:, 2]

    # Leakage-free stacked model (Elo diff + rolling form), trained on TRAIN only.
    data = _rolling_form_features(data)
    data["diff_scaled"] = data["rating_difference"] / ELO_SCALE
    data["is_bl1"] = (data["league_shortcut"] == "bl1").astype(float)
    stack_features = [
        "diff_scaled", "h_pts5", "h_gf5", "h_ga5", "a_pts5", "a_gf5", "a_ga5", "is_bl1",
        "elo_home_probability", "elo_draw_probability", "elo_away_probability",
    ]
    stack_probs, _ = fit_stacked_model(data, stack_features)
    data["stack_home_probability"] = stack_probs[:, 0]
    data["stack_draw_probability"] = stack_probs[:, 1]
    data["stack_away_probability"] = stack_probs[:, 2]

    train = data[data["season_start_year"].between(TRAIN_START, TRAIN_END)]
    test = data[data["season_start_year"].between(TEST_START, TEST_END)]

    metric_rows = []
    calibration_rows = []
    for split_name, frame in [("TRAIN", train), ("TEST", test)]:
        actual = frame["actual"].to_numpy(dtype=int)
        elo_p = frame[[
            "elo_home_probability", "elo_draw_probability", "elo_away_probability"
        ]].to_numpy(dtype=float)
        base_p = frame[[
            "baseline_home_probability", "baseline_draw_probability",
            "baseline_away_probability"
        ]].to_numpy(dtype=float)
        stack_p = frame[[
            "stack_home_probability", "stack_draw_probability", "stack_away_probability"
        ]].to_numpy(dtype=float)
        for model_name, probs in [("ELO_DAVIDSON", elo_p),
                                  ("HISTORICAL_BASELINE", base_p),
                                  ("ELO_STACKED", stack_p)]:
            metric_rows.append({
                "model_name": model_name,
                "data_split": split_name,
                "brier_score": multiclass_brier(actual, probs),
                "log_loss": multiclass_log_loss(actual, probs),
                "accuracy": multiclass_accuracy(actual, probs),
                "matches": len(frame),
            })
            if split_name == "TEST":
                calibration_rows.extend(calibration_table(actual, probs, model_name))

    predictions = data[[
        "match_id", "season_start_year", "league_shortcut", "kickoff_utc",
        "actual", "elo_home_probability", "elo_draw_probability",
        "elo_away_probability", "baseline_home_probability",
        "baseline_draw_probability", "baseline_away_probability",
    ]].copy()

    metrics = pd.DataFrame(metric_rows)
    calibration = pd.DataFrame(calibration_rows)
    params = {
        "davidson_nu": nu,
        "train_start": TRAIN_START,
        "train_end": TRAIN_END,
        "test_start": TEST_START,
        "test_end": TEST_END,
    }
    return predictions, metrics, calibration, params


def fit_poisson_irls(X, y, max_iter=1000, tolerance=1e-9):
    """Fit Poisson GLM coefficients by iteratively reweighted least squares."""
    beta = np.zeros(X.shape[1], dtype=float)
    beta[0] = np.log(max(y.mean(), 1e-6))

    def log_likelihood(coef):
        eta = np.clip(X @ coef, -20, 20)
        return float(np.sum(y * eta - np.exp(eta)))

    current_ll = log_likelihood(beta)
    for iteration in range(max_iter):
        mu = np.exp(np.clip(X @ beta, -20, 20))
        gradient = X.T @ (y - mu)
        hessian = X.T @ (mu[:, None] * X)
        step = np.linalg.solve(hessian, gradient)

        scale = 1.0
        while scale > 1e-8:
            candidate = beta + scale * step
            if log_likelihood(candidate) >= current_ll:
                break
            scale *= 0.5
        if scale <= 1e-8:
            return beta, iteration + 1, False

        beta = candidate
        current_ll = log_likelihood(candidate)
        if np.max(np.abs(scale * step)) < tolerance:
            return beta, iteration + 1, True
    return beta, max_iter, False


def fit_poisson_goal_model(matches, elo, home_advantage):
    """Fit Elo-to-goals Poisson means on training seasons only."""
    data = matches.loc[
        (matches["season_start_year"].between(TRAIN_START, TRAIN_END))
        & matches["is_finished"].astype(bool)
        & matches["home_goals_ft"].notna()
        & matches["away_goals_ft"].notna()
    ].copy()
    diff = (
        side_rating_before(elo, data, "home")
        + home_advantage
        - side_rating_before(elo, data, "away")
    ) / ELO_SCALE
    X = np.column_stack((np.ones(len(data)), diff))
    beta_home, _, _ = fit_poisson_irls(
        X, data["home_goals_ft"].to_numpy(dtype=float)
    )
    beta_away, _, _ = fit_poisson_irls(
        X, data["away_goals_ft"].to_numpy(dtype=float)
    )
    return {
        "home_intercept": float(beta_home[0]),
        "home_elo_coef": float(beta_home[1]),
        "away_intercept": float(beta_away[0]),
        "away_elo_coef": float(beta_away[1]),
    }
