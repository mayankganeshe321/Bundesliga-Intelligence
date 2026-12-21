# Analysis 08 — Attendance and Home Advantage

## Objective

Evaluate attendance coverage, stadium-level attendance patterns, and the relationship between match attendance and home-team points across Bundesliga 1 (BL1) and Bundesliga 2 (BL2).

## Scope

- 9,792 matches across 32 league-seasons.
- BL1 and BL2, 2010–2025.
- PostgreSQL source: `bundesliga.fact_match`, `bundesliga.fact_team_match`, and `bundesliga.dim_venue`.

## Methodology

1. Attendance coverage was calculated across all matches.
2. Match-level correlation used matches with positive attendance, excluding the source-reported value of 450,000.
3. Home points were defined as WIN = 3, DRAW = 1, LOSS = 0.
4. Pearson correlation measured linear association.
5. Spearman correlation used average ranks for tied observations.
6. A zero-inclusive sensitivity analysis assessed whether source-reported zeros materially changed the result.
7. League-season adjustment demeaned attendance and home points within each league-season.
8. A robustness test retained league-seasons with at least 30 usable matches.
9. Stadium averages used only `MANUALLY_MAPPED` venue records, grouped by canonical stadium. Zero attendance and the 450,000 anomaly were excluded from the average.

## Data Quality and Coverage

- Total matches: 9,792.
- Attendance available: 2,572.
- Attendance missing: 7,220.
- Attendance coverage: 26.27%.
- Source-reported zero attendance: 26.
- Negative attendance records: 0.
- Attendance values above 100,000: 1.
- Flagged value: 450,000.

Attendance availability is highly uneven across seasons. Consequently, the attendance analysis is based on a subset of the full match history and may not represent all seasons equally.

## Match-Level Correlation

Primary positive-attendance sample:

- Matches: 2,545.
- Average attendance: 32,111.24.
- Average home points: 1.5760.
- Pearson correlation: 0.097076.
- Spearman correlation: 0.073835.

Both coefficients indicate a weak positive association between attendance and home-team points.

## Sensitivity and Robustness

### Zero-inclusive sensitivity

Including 26 source-reported zero-attendance records:

- Matches: 2,571.
- Pearson correlation: 0.096205.

The correlation changes only marginally, indicating that these zero values do not materially alter the pooled Pearson result.

### League-season adjusted correlation

After removing league-season-specific means:

- Matches: 2,545.
- League-seasons: 27.
- Adjusted correlation: 0.124554.

### Minimum 30-match robustness test

Restricting the analysis to league-seasons with at least 30 usable observations:

- Matches: 2,425.
- Eligible league-seasons: 14.
- Adjusted correlation: 0.123703.

The weak positive association remains similar under this restriction.

## Season-Level Observations

Season-wise Pearson correlations vary considerably. Some seasons have very small samples, including seasons with only one, two, three, or four observations.

Correlations from these small samples are unstable and should not be interpreted as reliable season-level evidence. The season-level export is provided for transparency, not for ranking seasons by correlation strength.

## Stadium-Level Attendance

Only manually mapped venue records were included in the canonical stadium analysis.

- Canonical stadiums analysed: 15.
- Signal Iduna Park: 79,828.02 average attendance, 46 usable observations.
- Mercedes-Benz Arena: 52,325.32, 56 usable observations.
- RheinEnergieStadion: 47,525.00, 64 usable observations.
- Olympiastadion Berlin: 46,917.23, 80 usable observations.
- Weserstadion: 40,499.94, 78 usable observations.

These are observed averages from available records, not verified stadium capacities or complete historical attendance totals. Sample sizes differ substantially between venues.

## Source Anomalies and Venue Identity

One match contains an attendance value of 450,000:

- Match ID: 24299.
- Competition: BL2.
- Season: 2013.
- Venue ID: 427.

Raw API verification confirmed that the source itself reported this value. It was preserved in the database and anomaly export, but excluded from correlation and usable stadium-average calculations.

Zero attendance values were also confirmed in raw source records. They are described as source-reported zeros and are not assumed to represent verified physical attendance.

Only 47 manually mapped venue records were treated as trusted venue identities. Unverified venue records were not automatically merged.

Venue ID 654 contains the source city placeholder `Stadt` with Mercedes-Benz-Arena. The source value was preserved; no unsupported city correction was applied.

## Interpretation and Limitations

The results show a weak positive association between attendance and home-team points. The association remains weakly positive after league-season adjustment and the minimum-sample robustness restriction.

This analysis does not establish that larger crowds cause better home performance. Team strength, opponent strength, season context, match importance, stadium capacity, and other factors may influence both attendance and results.

No confidence intervals or formal significance tests are reported in this analysis. Correlation coefficients alone do not establish statistical significance.

The low and uneven attendance coverage is the principal limitation. Stadium comparisons are also restricted to manually mapped venue identities and available attendance observations.

## Deliverables

- `sql/analysis_08_attendance.sql`
- `sql/analysis_08_exports.sql`
- `sql/analysis_08_export_audit.sql`
- `reports/analysis_08/analysis_08_execution.txt`
- `reports/analysis_08/attendance_coverage.csv`
- `reports/analysis_08/attendance_match_correlation.csv`
- `reports/analysis_08/attendance_zero_sensitivity.csv`
- `reports/analysis_08/attendance_adjusted_correlation.csv`
- `reports/analysis_08/attendance_season_correlation.csv`
- `reports/analysis_08/stadium_attendance.csv`
- `reports/analysis_08/attendance_source_anomalies.csv`

## Independent Audit

All seven exported datasets were independently compared against database-derived expected results.

- Coverage mismatches: 0.
- Match correlation mismatches: 0.
- Zero sensitivity mismatches: 0.
- Adjusted correlation mismatches: 0.
- Season correlation mismatches: 0.
- Stadium attendance mismatches: 0.
- Source anomaly mismatches: 0.

**Final audit status: PASS — 7/7 checks.**

## Final Status

Analysis 08 export generation and independent validation are complete. Source anomalies and attendance coverage limitations are documented. The analysis is reproducible from the SQL scripts and exported CSV files.
