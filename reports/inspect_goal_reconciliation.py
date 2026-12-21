import json
import pandas as pd
from pathlib import Path

audit_path = Path("data/processed/final_goal_match_quality_audit.csv")

if not audit_path.exists():
    raise FileNotFoundError(f"Audit report not found: {audit_path}")

df = pd.read_csv(audit_path)

print("=" * 75)
print("GOAL EVENT RECONCILIATION — INDEPENDENT SUMMARY")
print("=" * 75)

eligible = df["goal_count_matches_ft"].notna()
mismatches = df.loc[eligible, "goal_count_matches_ft"].eq(False)

print("\nTOTAL MATCHES:", len(df))
print("ELIGIBLE MATCHES:", int(eligible.sum()))
print("MATCHES WITH COUNT MISMATCH:", int(mismatches.sum()))
print(
    "COUNT MISMATCH PERCENTAGE:",
    round(mismatches.sum() / eligible.sum() * 100, 4)
    if eligible.sum() else "N/A"
)

print("\nQUALITY STATUS:")
print(df["quality_status"].value_counts(dropna=False).to_string())

print("\nMISMATCHES BY LEAGUE:")
print(
    df.loc[mismatches]
    .groupby("league_shortcut")
    .size()
    .to_string()
)

print("\nMISMATCHES BY SEASON:")
print(
    df.loc[mismatches]
    .groupby(["league_shortcut", "season_start_year"])
    .size()
    .to_string()
)

print("\nMISMATCH EXAMPLES:")
cols = [
    "match_id", "league_shortcut", "season_start_year",
    "home_goals_ft", "away_goals_ft",
    "ft_total_goals", "goal_event_count",
    "valid_score_event_count", "quality_status"
]
print(df.loc[mismatches, cols].head(15).to_string(index=False))

print("\n" + "=" * 75)
print("RAW RESULT SELECTION RULE AUDIT")
print("=" * 75)

raw_dir = Path("data/raw")
result_names = {}
result_order_ids = {}
result_type_ids = {}

for file in sorted(raw_dir.glob("*.json")):
    with file.open(encoding="utf-8") as f:
        records = json.load(f)

    for match in records:
        for result in match.get("matchResults") or []:
            name = str(result.get("resultName"))
            order = str(result.get("resultOrderID"))
            type_id = str(result.get("resultTypeID"))

            result_names[name] = result_names.get(name, 0) + 1
            result_order_ids[order] = result_order_ids.get(order, 0) + 1
            result_type_ids[type_id] = result_type_ids.get(type_id, 0) + 1

print("\nRESULT NAMES:")
print(result_names)
print("\nRESULT ORDER IDS:")
print(result_order_ids)
print("\nRESULT TYPE IDS:")
print(result_type_ids)
