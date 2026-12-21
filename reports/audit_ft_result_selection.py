import json
from pathlib import Path
import pandas as pd

RAW = Path("data/raw")
AUDIT = Path("data/processed/final_goal_match_quality_audit.csv")

audit = pd.read_csv(AUDIT).set_index("match_id")

total = 0
or_vs_name = []
or_vs_order = []
missing_end = []
multiple_end = []

for file in sorted(RAW.glob("*.json")):
    with file.open(encoding="utf-8") as f:
        records = json.load(f)

    for match in records:
        total += 1
        mid = match.get("matchID")
        results = match.get("matchResults") or []

        selected_or = next(
            (r for r in results
             if r.get("resultName") == "Endergebnis"
             or r.get("resultTypeID") == 2),
            None
        )

        selected_name = next(
            (r for r in results
             if r.get("resultName") == "Endergebnis"),
            None
        )

        selected_order = next(
            (r for r in results
             if r.get("resultOrderID") == 1),
            None
        )

        if selected_name is None:
            missing_end.append(mid)
            continue

        if sum(
            1 for r in results
            if r.get("resultName") == "Endergebnis"
        ) > 1:
            multiple_end.append(mid)

        def score(r):
            if r is None:
                return None
            return (r.get("pointsTeam1"), r.get("pointsTeam2"))

        if score(selected_or) != score(selected_name):
            or_vs_name.append({
                "match_id": mid,
                "or_score": score(selected_or),
                "name_score": score(selected_name),
                "results": results
            })

        if score(selected_order) != score(selected_name):
            or_vs_order.append({
                "match_id": mid,
                "order_score": score(selected_order),
                "name_score": score(selected_name)
            })

print("=" * 75)
print("FULL-TIME RESULT SELECTION INDEPENDENT AUDIT")
print("=" * 75)
print("Total matches:", total)
print("Missing Endergebnis:", len(missing_end))
print("Multiple Endergebnis records:", len(multiple_end))
print("OR selection differs from Endergebnis:", len(or_vs_name))
print("Order ID 1 differs from Endergebnis:", len(or_vs_order))

if or_vs_name:
    print("\nFIRST 10 OR-SELECTION MISMATCHES:")
    for row in or_vs_name[:10]:
        print(row)

if or_vs_order:
    print("\nFIRST 10 ORDER-SELECTION MISMATCHES:")
    for row in or_vs_order[:10]:
        print(row)

print("\nAUDIT COMPLETE. NO SOURCE DATA MODIFIED.")
