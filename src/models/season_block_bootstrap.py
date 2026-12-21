import getpass
import os
import numpy as np
import pandas as pd
import psycopg2

PREDICTION_FILE = "reports/calibration/temperature_scaled_predictions.csv"
OUTPUT_FILE = "reports/calibration/season_block_bootstrap.csv"

N_BOOTSTRAPS = 10_000
RANDOM_SEED = 42
EPSILON = 1e-12

print("=" * 72)
print("CORRECTED SEASON-BLOCK BOOTSTRAP")
print("=" * 72)

# 1. Load predictions
df = pd.read_csv(PREDICTION_FILE)

required = [
    "match_id", "actual_outcome",
    "raw_home_prob", "raw_draw_prob", "raw_away_prob",
    "calibrated_home_prob", "calibrated_draw_prob",
    "calibrated_away_prob",
    "baseline_home_prob", "baseline_draw_prob",
    "baseline_away_prob"
]

missing = [c for c in required if c not in df.columns]
if missing:
    raise ValueError(f"Missing prediction columns: {missing}")

print(f"\nPredictions loaded: {len(df):,}")

# 2. Fetch season metadata
password = getpass.getpass("PostgreSQL password: ")

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    dbname="bundesliga_intelligence",
    user="postgres",
    password=password
)

try:
    ids = tuple(int(x) for x in df["match_id"].unique())

    query = """
        SELECT match_id, season_start_year, league_shortcut
        FROM bundesliga.fact_match
        WHERE match_id = ANY(%s);
    """

    metadata = pd.read_sql_query(query, conn, params=(list(ids),))
finally:
    conn.close()

df["match_id"] = df["match_id"].astype(int)
metadata["match_id"] = metadata["match_id"].astype(int)

df = df.merge(
    metadata,
    on="match_id",
    how="left",
    validate="one_to_one"
)

if df["season_start_year"].isna().any():
    raise ValueError("Some matches could not be mapped to seasons.")

df["season_start_year"] = df["season_start_year"].astype(int)

print(f"Matches mapped: {len(df):,}")
print(f"Season blocks: {df['season_start_year'].nunique()}")

print("\nMatches per season:")
print(df.groupby("season_start_year").size().to_string())

# 3. Actual outcomes
outcome_map = {
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}

actual = (
    df["actual_outcome"]
    .astype(str).str.upper().str.strip()
    .map(outcome_map)
)

if actual.isna().any():
    raise ValueError("Unknown actual outcome labels detected.")

actual_idx = actual.to_numpy(dtype=int)
one_hot = np.eye(3)[actual_idx]

# 4. Probability loading and normalization
def get_probabilities(prefix):
    cols = [
        f"{prefix}_home_prob",
        f"{prefix}_draw_prob",
        f"{prefix}_away_prob"
    ]

    probs = df[cols].to_numpy(dtype=float)

    if not np.isfinite(probs).all():
        raise ValueError(f"Invalid probabilities in {prefix}.")

    if (probs < 0).any() or (probs > 1).any():
        raise ValueError(f"Probabilities outside [0,1] in {prefix}.")

    probs = np.clip(probs, EPSILON, 1.0)
    probs = probs / probs.sum(axis=1, keepdims=True)

    return probs

models = {
    "RAW_ELO": get_probabilities("raw"),
    "CALIBRATED_ELO": get_probabilities("calibrated"),
    "BASELINE": get_probabilities("baseline")
}

# 5. Per-match losses
def calculate_losses(probs):
    selected = probs[np.arange(len(actual_idx)), actual_idx]

    log_loss = -np.log(selected)

    brier = np.sum(
        (probs - one_hot) ** 2,
        axis=1
    )

    return log_loss, brier

losses = {
    name: calculate_losses(probs)
    for name, probs in models.items()
}

print(f"\nClipping epsilon: {EPSILON}")

print("\nObserved metrics:")
for name, (log_losses, brier_losses) in losses.items():
    print(
        f"{name}: Log Loss={log_losses.mean():.9f}, "
        f"Brier={brier_losses.mean():.9f}"
    )

# 6. Season blocks
df["_row_index"] = np.arange(len(df))

season_blocks = [
    group["_row_index"].to_numpy()
    for _, group in df.groupby("season_start_year", sort=True)
]

n_blocks = len(season_blocks)

if n_blocks < 5:
    raise ValueError(
        f"Only {n_blocks} season blocks. "
        "Insufficient blocks for this analysis."
    )

print(f"\nBootstrap iterations: {N_BOOTSTRAPS:,}")
print(f"Blocks sampled per iteration: {n_blocks}")

# 7. Paired block bootstrap
comparisons = [
    ("RAW_ELO", "CALIBRATED_ELO"),
    ("RAW_ELO", "BASELINE")
]

rng = np.random.default_rng(RANDOM_SEED)
results = []

for first, second in comparisons:

    for metric_index, metric_name in [
        (0, "LOG_LOSS"),
        (1, "BRIER")
    ]:

        first_loss = losses[first][metric_index]
        second_loss = losses[second][metric_index]

        # Positive = second model has lower loss.
        per_match_difference = first_loss - second_loss
        observed = float(per_match_difference.mean())

        bootstrap_values = np.empty(N_BOOTSTRAPS)

        for b in range(N_BOOTSTRAPS):
            selected_blocks = rng.integers(
                0, n_blocks, size=n_blocks
            )

            sampled_indices = np.concatenate([
                season_blocks[i] for i in selected_blocks
            ])

            bootstrap_values[b] = np.mean(
                per_match_difference[sampled_indices]
            )

        low, high = np.percentile(
            bootstrap_values, [2.5, 97.5]
        )

        if low > 0:
            interpretation = f"{second} significantly better"
        elif high < 0:
            interpretation = f"{first} significantly better"
        else:
            interpretation = "No conclusive difference"

        results.append({
            "comparison": f"{first}_VS_{second}",
            "metric": metric_name,
            "observed_difference_first_minus_second": observed,
            "ci_95_lower": float(low),
            "ci_95_upper": float(high),
            "season_blocks": n_blocks,
            "bootstrap_iterations": N_BOOTSTRAPS,
            "clipping_epsilon": EPSILON,
            "interpretation": interpretation
        })

        print(f"\n{first} vs {second} | {metric_name}")
        print(f"Observed difference: {observed:.9f}")
        print(f"95% CI: [{low:.9f}, {high:.9f}]")
        print(f"Result: {interpretation}")

# 8. Save results
os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

pd.DataFrame(results).to_csv(
    OUTPUT_FILE,
    index=False
)

print("\n" + "=" * 72)
print("CORRECTED SEASON-BLOCK BOOTSTRAP COMPLETED")
print("=" * 72)
print(f"Results saved: {OUTPUT_FILE}")

if n_blocks < 10:
    print(
        "\nWARNING: Fewer than 10 season blocks. "
        "Confidence intervals may be unstable."
    )
