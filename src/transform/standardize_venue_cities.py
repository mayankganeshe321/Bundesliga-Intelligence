
import pandas as pd
import re
from pathlib import Path


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

INPUT_FILE = Path("data/processed/dim_venue_standardized.csv")

OUTPUT_DIR = Path("data/processed")

OUTPUT_FILE = OUTPUT_DIR / "dim_venue_city_standardized.csv"

REPORT_FILE = OUTPUT_DIR / "venue_city_standardization_report.csv"


# --------------------------------------------------
# 1. LOAD DATA
# --------------------------------------------------

df = pd.read_csv(INPUT_FILE)

print("=" * 70)
print("VENUE CITY STANDARDIZATION")
print("=" * 70)

print(f"\nOriginal records: {len(df)}")


# --------------------------------------------------
# 2. CLEAN CITY FORMATTING
# --------------------------------------------------

def clean_city(value):

    if pd.isna(value):
        return None

    value = str(value).strip()

    # Remove surrounding quotation marks
    value = value.strip('"').strip("'")

    # Remove extra spaces and tabs
    value = re.sub(r"\s+", " ", value)

    if value == "":
        return None

    return value


df["city"] = df["city"].apply(clean_city)


# --------------------------------------------------
# 3. HANDLE INVALID PLACEHOLDERS
# --------------------------------------------------

invalid_cities = [
    "stadt",
    "sorry",
]

df["city_cleaned"] = df["city"].copy()

df.loc[
    df["city_cleaned"].str.lower().isin(invalid_cities),
    "city_cleaned"
] = None


# --------------------------------------------------
# 4. STANDARDIZE CITY NAMES
# --------------------------------------------------

city_mapping = {

    "Gladbach": "Mönchengladbach",

    "Frankfurt am Main": "Frankfurt",

    "Aue-Bad Schlema": "Aue",

    "Kalsruhe": "Karlsruhe",

    "Leibzig": "Leipzig",

    "Leverfkusen": "Leverkusen",

    "Hamburgt": "Hamburg",

    "Geldenkirchen": "Gelsenkirchen",

}

df["city_standardized"] = (
    df["city_cleaned"]
    .replace(city_mapping)
)


# --------------------------------------------------
# 5. GENERATE STANDARDIZATION STATUS
# --------------------------------------------------

def get_status(row):

    original = row["city"]
    standardized = row["city_standardized"]

    if pd.isna(standardized):
        return "MISSING_OR_INVALID"

    if original != standardized:
        return "STANDARDIZED"

    return "UNCHANGED"


df["city_standardization_status"] = df.apply(
    get_status,
    axis=1
)


# --------------------------------------------------
# 6. CREATE CITY STANDARDIZATION REPORT
# --------------------------------------------------

report = df[
    [
        "venue_id",
        "city",
        "city_standardized",
        "stadium",
        "city_standardization_status",
    ]
].copy()


# --------------------------------------------------
# 7. SAVE OUTPUT FILES
# --------------------------------------------------

df.to_csv(
    OUTPUT_FILE,
    index=False
)

report.to_csv(
    REPORT_FILE,
    index=False
)


# --------------------------------------------------
# 8. SUMMARY
# --------------------------------------------------

print("\nSTANDARDIZATION SUMMARY")

print(f"Total records: {len(df)}")

print(
    "Standardized cities:",
    (df["city_standardization_status"] == "STANDARDIZED").sum()
)

print(
    "Unchanged cities:",
    (df["city_standardization_status"] == "UNCHANGED").sum()
)

print(
    "Missing or invalid cities:",
    (df["city_standardization_status"] == "MISSING_OR_INVALID").sum()
)

print(
    "Unique standardized cities:",
    df["city_standardized"].nunique()
)

print("\nOUTPUT FILES")

print(f"Standardized dataset: {OUTPUT_FILE}")

print(f"Standardization report: {REPORT_FILE}")


# --------------------------------------------------
# 9. FINAL CHECK
# --------------------------------------------------

print("\nCITY STANDARDIZATION STATUS")

print(
    df["city_standardization_status"]
    .value_counts(dropna=False)
    .to_string()
)

print("\n" + "=" * 70)
print("CITY STANDARDIZATION COMPLETED")
print("=" * 70)
