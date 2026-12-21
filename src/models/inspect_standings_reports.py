from pathlib import Path
import pandas as pd

base = Path("reports/standings_validation")

summary = pd.read_csv(base / "standings_season_summary.csv")
comparison = pd.read_csv(base / "standings_team_comparison.csv")
mismatches = pd.read_csv(base / "standings_mismatches.csv")

print("=" * 75)
print("HISTORICAL STANDINGS VALIDATION REPORT")
print("=" * 75)

print("\nSUMMARY SHAPE:", summary.shape)
print("SUMMARY COLUMNS:", summary.columns.tolist())

print("\nSEASON-WISE VALIDATION:")
print(summary.to_string(index=False))

print("\nTOTAL SEASONS:", len(summary))
print("PERFECT SEASONS:",
      (summary["all_metrics_matching_teams"] == summary["matched_teams"]).sum())

print("TOTAL MATCHED TEAMS:", summary["matched_teams"].sum())
print("TOTAL PERFECT TEAM RECORDS:",
      summary["all_metrics_matching_teams"].sum())

print("\nMISMATCHES BY LEAGUE AND SEASON:")

if not mismatches.empty:
    print(
        mismatches.groupby(["league", "season"])
        .size()
        .reset_index(name="mismatch_count")
        .to_string(index=False)
    )
else:
    print("No mismatches.")

print("\nBL2 2010 API ANOMALY:")

bl2 = comparison[
    (comparison["league"] == "bl2") &
    (comparison["season"] == 2010)
]

print("Rows:", len(bl2))

if not bl2.empty:
    print(bl2.to_string(index=False))

