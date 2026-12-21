import getpass
import numpy as np
import pandas as pd
import psycopg2

INPUT = "reports/calibration/davidson_experiment_predictions.csv"
OUTPUT = "reports/calibration/davidson_season_block_bootstrap.csv"

N_BOOTSTRAPS = 10000
SEED = 42
EPSILON = 1e-12

print("PostgreSQL password:")
password = getpass.getpass()

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=password
)

cur = conn.cursor()
cur.execute("""
    SELECT match_id, season_start_year
    FROM bundesliga.fact_match
""")

season_df = pd.DataFrame(
    cur.fetchall(),
    columns=["match_id", "season"]
)

cur.close()
conn.close()

df = pd.read_csv(INPUT)
df = df[df["data_split"] == "TEST"].copy()
df = df.merge(season_df, on="match_id", how="left")

if df["season"].isna().any():
    raise ValueError("Missing season mapping detected.")

actual = df["actual_outcome"].map({
    "HOME_WIN": 0,
    "DRAW": 1,
    "AWAY_WIN": 2
}).to_numpy()

raw = df[
    ["elo_home_prob", "elo_draw_prob", "elo_away_prob"]
].to_numpy(float)

dav = df[
    ["davidson_home_prob", "davidson_draw_prob", "davidson_away_prob"]
].to_numpy(float)

idx = np.arange(len(df))
raw_actual = raw[idx, actual]

# Remove five original Elo zero-probability cases.
keep = raw_actual > 1e-10

df = df.loc[keep].reset_index(drop=True)
actual = actual[keep]
raw = raw[keep]
dav = dav[keep]

targets = np.eye(3)[actual]

raw_ll = -np.log(np.maximum(raw[np.arange(len(df)), actual], EPSILON))
dav_ll = -np.log(np.maximum(dav[np.arange(len(df)), actual], EPSILON))

raw_br = np.square(raw - targets).sum(axis=1)
dav_br = np.square(dav - targets).sum(axis=1)

df["ll_diff"] = raw_ll - dav_ll
df["brier_diff"] = raw_br - dav_br

seasons = sorted(df["season"].unique())

groups = {
    season: df.loc[
        df["season"] == season,
        ["ll_diff", "brier_diff"]
    ].to_numpy()
    for season in seasons
}

rng = np.random.default_rng(SEED)
results = []

print("=" * 65)
print("DAVIDSON SEASON-BLOCK BOOTSTRAP")
print("=" * 65)
print("Matches:", len(df))
print("Seasons:", seasons)
print("Season blocks:", len(seasons))
print("Iterations:", N_BOOTSTRAPS)

for metric_index, metric_name in enumerate(["LOG_LOSS", "BRIER"]):

    column = "ll_diff" if metric_index == 0 else "brier_diff"
    observed = df[column].mean()

    boot = np.empty(N_BOOTSTRAPS)

    for i in range(N_BOOTSTRAPS):
        sampled = rng.choice(
            seasons,
            size=len(seasons),
            replace=True
        )

        values = np.concatenate([
            groups[season][:, metric_index]
            for season in sampled
        ])

        boot[i] = values.mean()

    lower, upper = np.percentile(boot, [2.5, 97.5])
    positive = np.mean(boot > 0)

    print("\n" + "-" * 55)
    print(metric_name)
    print("-" * 55)
    print(f"Observed improvement : {observed:.9f}")
    print(f"95% CI               : [{lower:.9f}, {upper:.9f}]")
    print(f"Bootstrap P(diff > 0): {positive:.4%}")

    results.append({
        "metric": metric_name,
        "observed_improvement": observed,
        "ci_lower": lower,
        "ci_upper": upper,
        "bootstrap_fraction_positive": positive,
        "season_blocks": len(seasons),
        "matches": len(df)
    })

pd.DataFrame(results).to_csv(OUTPUT, index=False)

print("\nSaved:", OUTPUT)
print("SEASON-BLOCK BOOTSTRAP COMPLETED")
