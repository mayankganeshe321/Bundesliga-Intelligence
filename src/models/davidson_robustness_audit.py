import getpass
import numpy as np
import pandas as pd
import psycopg2

INPUT = "reports/calibration/davidson_experiment_predictions.csv"
OUTPUT_DIR = "reports/calibration"

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

EPSILON = 1e-12

print("=" * 68)
print("DAVIDSON SEASON AND LEAGUE ROBUSTNESS AUDIT")
print("=" * 68)

df = pd.read_csv(INPUT)

password = getpass.getpass("PostgreSQL password: ")

connection = psycopg2.connect(
    **DB_CONFIG,
    password=password
)

try:
    mapping = pd.read_sql_query("""
        SELECT
            match_id,
            league_shortcut,
            season_start_year
        FROM bundesliga.fact_match
    """, connection)
finally:
    connection.close()

df = df.merge(
    mapping,
    on="match_id",
    how="left",
    validate="one_to_one"
)

if df["league_shortcut"].isna().any():
    raise ValueError("Some match IDs could not be mapped.")

df["season"] = df["season_start_year"].astype(int)

df = df[df["data_split"] == "TEST"].copy()

actual = df["actual_outcome"].map({
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}).to_numpy()

probability_columns = {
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

for name, columns in probability_columns.items():
    df[name + "_P"] = list(
        df[columns].to_numpy(dtype=float)
    )


def metrics(group, model):

    probabilities = np.vstack(group[model + "_P"].to_numpy())

    y = group["actual_outcome"].map({
        "HOME_WIN": 0,
        "DRAW": 1,
        "AWAY_WIN": 2
    }).to_numpy()

    selected = probabilities[
        np.arange(len(y)),
        y
    ]

    log_loss = -np.log(
        np.maximum(selected, EPSILON)
    ).mean()

    one_hot = np.eye(3)[y]

    brier = np.square(
        probabilities - one_hot
    ).sum(axis=1).mean()

    accuracy = (
        probabilities.argmax(axis=1) == y
    ).mean()

    return accuracy, brier, log_loss


def evaluate_group(group, label, value):

    model_results = {}

    for model in probability_columns:

        model_results[model] = metrics(
            group,
            model
        )

    raw = model_results["RAW_ELO"]
    davidson = model_results["DAVIDSON"]
    baseline = model_results["BASELINE"]

    return {
        "group_type": label,
        "group": value,
        "matches": len(group),

        "raw_accuracy": raw[0],
        "davidson_accuracy": davidson[0],
        "baseline_accuracy": baseline[0],

        "raw_brier": raw[1],
        "davidson_brier": davidson[1],
        "baseline_brier": baseline[1],

        "raw_log_loss": raw[2],
        "davidson_log_loss": davidson[2],
        "baseline_log_loss": baseline[2],

        "raw_minus_davidson_brier": raw[1] - davidson[1],
        "raw_minus_davidson_log_loss": raw[2] - davidson[2],

        "raw_minus_baseline_brier": raw[1] - baseline[1],
        "raw_minus_baseline_log_loss": raw[2] - baseline[2],
    }


results = []

for league, group in df.groupby("league_shortcut"):
    results.append(
        evaluate_group(
            group,
            "LEAGUE",
            league
        )
    )

for season, group in df.groupby("season"):
    results.append(
        evaluate_group(
            group,
            "SEASON",
            str(season)
        )
    )

for (league, season), group in df.groupby(
    ["league_shortcut", "season"]
):
    results.append(
        evaluate_group(
            group,
            "LEAGUE_SEASON",
            f"{league}_{season}"
        )
    )

result_df = pd.DataFrame(results)

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 220)
pd.set_option("display.float_format", "{:.6f}".format)

print("\n" + "=" * 68)
print("LEAGUE-WISE RESULTS")
print("=" * 68)

print(
    result_df[
        result_df["group_type"] == "LEAGUE"
    ].to_string(index=False)
)

print("\n" + "=" * 68)
print("SEASON-WISE RESULTS")
print("=" * 68)

print(
    result_df[
        result_df["group_type"] == "SEASON"
    ].to_string(index=False)
)

print("\n" + "=" * 68)
print("LEAGUE-SEASON RESULTS")
print("=" * 68)

print(
    result_df[
        result_df["group_type"] == "LEAGUE_SEASON"
    ].to_string(index=False)
)

league_season = result_df[
    result_df["group_type"] == "LEAGUE_SEASON"
]

print("\n" + "=" * 68)
print("DAVIDSON CONSISTENCY SUMMARY")
print("=" * 68)

for metric in [
    "raw_minus_davidson_log_loss",
    "raw_minus_davidson_brier"
]:

    values = league_season[metric]

    print("\n", metric)
    print("Positive:", int((values > 0).sum()))
    print("Negative:", int((values < 0).sum()))
    print("Ties:", int((values == 0).sum()))
    print("Mean:", values.mean())
    print("Median:", values.median())
    print("Minimum:", values.min())
    print("Maximum:", values.max())

output_path = (
    f"{OUTPUT_DIR}/davidson_robustness_results.csv"
)

result_df.to_csv(
    output_path,
    index=False
)

print("\nSaved:", output_path)
print("ROBUSTNESS AUDIT COMPLETED")
