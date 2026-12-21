import numpy as np
import pandas as pd

INPUT = "reports/calibration/davidson_experiment_predictions.csv"
OUTPUT = "reports/calibration/davidson_paired_bootstrap.csv"

N_BOOTSTRAPS = 10000
SEED = 42
EPSILON = 1e-12

df = pd.read_csv(INPUT)
df = df[df["data_split"] == "TEST"].copy()

actual = df["actual_outcome"].map({
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}).to_numpy()

models = {
    "RAW_ELO": [
        "elo_home_prob",
        "elo_draw_prob",
        "elo_away_prob"
    ],
    "DAVIDSON": [
        "davidson_home_prob",
        "davidson_draw_prob",
        "davidson_away_prob"
    ],
    "BASELINE": [
        "baseline_home_prob",
        "baseline_draw_prob",
        "baseline_away_prob"
    ]
}

def per_match_losses(probability_columns):

    probabilities = df[probability_columns].to_numpy(
        dtype=float
    )

    selected = probabilities[
        np.arange(len(actual)),
        actual
    ]

    log_loss = -np.log(
        np.maximum(selected, EPSILON)
    )

    one_hot = np.eye(3)[actual]

    brier = np.square(
        probabilities - one_hot
    ).sum(axis=1)

    return log_loss, brier


losses = {
    name: per_match_losses(columns)
    for name, columns in models.items()
}

comparisons = [
    ("RAW_ELO", "DAVIDSON"),
    ("RAW_ELO", "BASELINE"),
    ("DAVIDSON", "BASELINE")
]

rng = np.random.default_rng(SEED)
results = []

print("=" * 68)
print("DAVIDSON PAIRED IID BOOTSTRAP")
print("=" * 68)

print("Test matches:", len(df))
print("Bootstrap iterations:", N_BOOTSTRAPS)
print("Random seed:", SEED)

for first, second in comparisons:

    print("\n" + "-" * 60)
    print(f"{first} VS {second}")
    print("-" * 60)

    for metric_index, metric_name in [
        (0, "LOG_LOSS"),
        (1, "BRIER")
    ]:

        first_loss = losses[first][metric_index]
        second_loss = losses[second][metric_index]

        differences = first_loss - second_loss

        observed = differences.mean()

        bootstrap_means = np.empty(N_BOOTSTRAPS)

        for iteration in range(N_BOOTSTRAPS):

            indices = rng.integers(
                0,
                len(differences),
                size=len(differences)
            )

            bootstrap_means[iteration] = (
                differences[indices].mean()
            )

        lower, upper = np.quantile(
            bootstrap_means,
            [0.025, 0.975]
        )

        positive_fraction = np.mean(
            bootstrap_means > 0
        )

        print(f"\n{metric_name}")
        print(f"Observed improvement : {observed:.9f}")
        print(f"95% CI               : [{lower:.9f}, {upper:.9f}]")
        print(f"Bootstrap P(diff > 0): {positive_fraction:.4%}")

        results.append({
            "comparison": f"{first}_VS_{second}",
            "metric": metric_name,
            "observed_difference": observed,
            "ci_lower": lower,
            "ci_upper": upper,
            "bootstrap_fraction_positive": positive_fraction,
            "bootstrap_iterations": N_BOOTSTRAPS
        })

result_df = pd.DataFrame(results)

result_df.to_csv(
    OUTPUT,
    index=False
)

print("\n" + "=" * 68)
print("BOOTSTRAP COMPLETED")
print("Saved:", OUTPUT)
