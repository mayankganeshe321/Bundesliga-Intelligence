
import pandas as pd
import re
from pathlib import Path


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

INPUT_FILE = Path("data/processed/dim_venue.csv")
OUTPUT_DIR = Path("data/processed")

OUTPUT_FILE = OUTPUT_DIR / "dim_venue_standardized.csv"
MAPPING_FILE = OUTPUT_DIR / "venue_canonical_mapping.csv"


# --------------------------------------------------
# 1. LOAD VENUE DATA
# --------------------------------------------------

df = pd.read_csv(INPUT_FILE)

print("=" * 70)
print("VENUE STANDARDIZATION")
print("=" * 70)

print(f"\nOriginal venue records: {len(df)}")


# --------------------------------------------------
# 2. CLEAN TEXT FORMATTING
# --------------------------------------------------

def clean_text(value):

    if pd.isna(value):
        return None

    value = str(value).strip()

    # Remove unwanted surrounding quotation marks
    value = value.strip('"').strip("'")

    # Replace multiple spaces and tabs with one space
    value = re.sub(r"\s+", " ", value)

    # Convert empty strings to None
    if value == "":
        return None

    return value


df["city"] = df["city"].apply(clean_text)
df["stadium"] = df["stadium"].apply(clean_text)


# --------------------------------------------------
# 3. CORRECT VERIFIED TYPOGRAPHICAL ERRORS
# --------------------------------------------------

city_corrections = {
    "Leibzig": "Leipzig",
    "Leverfkusen": "Leverkusen",
    "Hamburgt": "Hamburg",
    "Kalsruhe": "Karlsruhe",
    "Geldenkirchen": "Gelsenkirchen",
}

df["city"] = df["city"].replace(city_corrections)

# Correct only clear formatting / spelling issues.
stadium_corrections = {
    "Commerzbank-Arema": "Commerzbank-Arena",
    "Frankfurter Voksbankstadion": "Frankfurter Volksbank Stadion",
    "Revirpowerstadion": "rewirpowerSTADION",
    "Revirpower-Stadion": "rewirpowerSTADION",
    "Alianz Arena": "Allianz Arena",
    "Alianz-Arena": "Allianz Arena",
    "Stadio der Freundschaft": "Stadion der Freundschaft",
}

df["stadium"] = df["stadium"].replace(stadium_corrections)


# --------------------------------------------------
# 4. CREATE COMPARISON KEYS
# --------------------------------------------------

def normalize_for_matching(value):

    if pd.isna(value):
        return None

    value = str(value).lower().strip()

    # Remove punctuation and whitespace for comparison
    value = re.sub(r"[^a-z0-9]", "", value)

    return value


df["city_key"] = df["city"].apply(normalize_for_matching)
df["stadium_key"] = df["stadium"].apply(normalize_for_matching)


# --------------------------------------------------
# 5. MANUAL CANONICAL VENUE MAPPING
# --------------------------------------------------
# This mapping is intentionally conservative.
# Only use mappings that have been verified.
# Unverified venue IDs remain separate.

canonical_mapping = {
    # Dortmund
    35: "Signal Iduna Park",
    974: "Signal Iduna Park",

    # Berlin
    22: "Olympiastadion Berlin",
    977: "Olympiastadion Berlin",
    934: "Olympiastadion Berlin",

    # Wolfsburg
    20: "Volkswagen Arena",
    435: "Volkswagen Arena",
    652: "Volkswagen Arena",

    # Bremen
    36: "Weserstadion",
    492: "Weserstadion",

    # Düsseldorf
    1295: "Merkur Spiel-Arena",
    1315: "Merkur Spiel-Arena",

    # Nürnberg
    432: "Max-Morlock-Stadion",
    486: "Max-Morlock-Stadion",
    1111: "Max-Morlock-Stadion",

    # Freiburg
    966: "Schwarzwald-Stadion",
    970: "Schwarzwald-Stadion",
    1085: "Schwarzwald-Stadion",

    # Karlsruhe
    74: "Wildparkstadion",
    905: "Wildparkstadion",
    616: "Wildparkstadion",

    # Braunschweig
    61: "Eintracht-Stadion",
    350: "Eintracht-Stadion",
    942: "Eintracht-Stadion",

    # Bochum
    190: "rewirpowerSTADION",
    409: "rewirpowerSTADION",
    773: "rewirpowerSTADION",
    774: "rewirpowerSTADION",

    # Hamburg
    73: "Millerntor-Stadion",
    723: "Millerntor-Stadion",
    777: "Millerntor-Stadion",
    1106: "Millerntor-Stadion",
    1151: "Millerntor-Stadion",

    # Köln
    31: "RheinEnergieStadion",
    427: "RheinEnergieStadion",
    509: "RheinEnergieStadion",
    978: "RheinEnergieStadion",

    # Mainz
    465: "Coface Arena",
    785: "Coface Arena",

    # Stuttgart
    493: "Mercedes-Benz Arena",
    709: "Mercedes-Benz Arena",
    426: "Mercedes-Benz Arena",
    654: "Mercedes-Benz Arena",

    # Aue
    10: "Erzgebirgsstadion",
    847: "Erzgebirgsstadion",
    906: "Erzgebirgsstadion",
    1344: "Erzgebirgsstadion",

}

df["canonical_stadium"] = df["venue_id"].map(canonical_mapping)

# Keep original stadium name when no verified mapping exists
df["canonical_stadium"] = df["canonical_stadium"].fillna(df["stadium"])


# --------------------------------------------------
# 6. CREATE CANONICAL MAPPING REPORT
# --------------------------------------------------

mapping_df = df[
    [
        "venue_id",
        "city",
        "stadium",
        "canonical_stadium",
    ]
].copy()

mapping_df["mapping_status"] = mapping_df["venue_id"].apply(
    lambda x: "MANUALLY_MAPPED" if x in canonical_mapping else "UNVERIFIED"
)


# --------------------------------------------------
# 7. SAVE OUTPUTS
# --------------------------------------------------

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df.to_csv(OUTPUT_FILE, index=False)

mapping_df.to_csv(MAPPING_FILE, index=False)


# --------------------------------------------------
# 8. DATA QUALITY SUMMARY
# --------------------------------------------------

print("\nSTANDARDIZATION SUMMARY")

print(f"Total venue records: {len(df)}")
print(f"Manually mapped records: {len(canonical_mapping)}")
print(f"Unverified records: {(mapping_df['mapping_status'] == 'UNVERIFIED').sum()}")

print(f"Missing cities: {df['city'].isna().sum()}")
print(f"Missing stadium names: {df['stadium'].isna().sum()}")

print("\nOUTPUT FILES")

print(f"Standardized data: {OUTPUT_FILE}")
print(f"Canonical mapping: {MAPPING_FILE}")

print("\n" + "=" * 70)
print("VENUE STANDARDIZATION COMPLETED")
print("=" * 70)
