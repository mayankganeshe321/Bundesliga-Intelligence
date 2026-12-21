from pathlib import Path
import pandas as pd

path = Path("reports/standings_validation/standings_mismatches.csv")
df = pd.read_csv(path)

print("=" * 75)
print("STANDINGS MISMATCH FILE INSPECTION")
print("=" * 75)

print("\nShape:", df.shape)
print("\nColumns:")
for column in df.columns:
    print("-", column)

print("\nData types:")
print(df.dtypes.to_string())

print("\nFirst 5 rows:")
print(df.head().to_string(index=False))

print("\nBL2 2010-related values, if identifiable:")

for column in df.columns:
    if column.lower() in ("league", "league_shortcut"):
        print(df[df[column].astype(str).str.lower() == "bl2"].to_string(index=False))

