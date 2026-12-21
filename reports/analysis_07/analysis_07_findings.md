# Analysis 07 — Top 10 Scorers per Season and Penalty Share

## Objective

Identify the top 10 goal scorers in each Bundesliga 1 (BL1) and Bundesliga 2 (BL2) season from 2010 to 2025, and calculate the proportion of each player's goals scored from penalties.

## Methodology

- Source: bundesliga.fact_goal.
- Player identity: goal_getter_id.
- Unknown scorer sentinel: goal_getter_id = 0.
- Unknown scorer events were excluded from player rankings, not deleted from the source dataset.
- Player names were normalized for whitespace and consolidated by scorer ID.
- Ranking uses RANK() partitioned by league and season, ordered by total goals descending.
- Tied players retain the same rank. Consequently, some seasons contain more than 10 exported records.
- Penalty share = penalty goals / total goals * 100.
- Penalty percentages are rounded to two decimal places.

## Data Quality and Validation

Initial scorer identity audit:
- Total distinct scorer IDs: 4,016.
- IDs with one consistent observed name: 4,015.
- IDs with multiple conflicting names: 0.
- Goal events with missing scorer names: 3,407.

The 3,407 unidentified events all use scorer ID 0.
- Affected league-seasons: 28.
- Events with ID 0 and penalty flag TRUE: 64.
- ID 0 events were excluded from player-level ranking.

Corrected export:
- Exported records: 353.
- League-seasons covered: 32.
- Invalid player IDs: 0.
- Invalid ranks: 0.
- Invalid penalty counts: 0.
- Incorrect penalty percentages: 0.
- Independent source-versus-export mismatches: 0.

Audit status: PASS.

## BL1 Findings

Scorer identity coverage ranged from 96.06% to 100.00%.

Highest identified season scorer:
- Robert Lewandowski — 41 goals in 2020.

Other notable season leaders:
- Robert Lewandowski — 36 goals in 2019.
- Robert Lewandowski — 35 goals in 2021.
- H. Kane — 36 goals in 2025.
- H. Kane — 34 goals in 2023.

Top-10 identified scorer records:
- Records: 173.
- Combined goals: 2,717.
- Penalty goals: 297.
- Penalty share: 10.93%.

BL1 rankings have comparatively high scorer identity coverage, although missing identities may still affect some close ranking positions.

## BL2 Findings

Scorer identity coverage varied substantially.

Notable low-coverage seasons:
- 2011: 60.22%.
- 2014: 33.46%.
- 2015: 42.84%.
- 2018: 67.98%.
- 2019: 59.34%.
- 2023: 69.48%.
- 2024: 36.16%.
- 2025: 69.86%.

Highest identified season scorer:
- S. Terodde — 28 goals in 2021.

Other identified leaders include:
- Kumbela — 19 goals in 2012.
- S. Dursun — 18 goals in 2020.
- H. Tabakovic — 17 goals in 2023.
- Noel Futkeu — 14 goals in 2025.

Top-10 identified scorer records:
- Records: 180.
- Combined goals: 1,762.
- Penalty goals: 154.
- Penalty share: 8.74%.

Important limitation:
BL2 seasons with low scorer identity coverage cannot be treated as complete top-scorer rankings. For example, only 33.46% of BL2 2014 goal events have an identified scorer. The observed six-goal leaders in that season are therefore not reliable evidence of the actual league-leading scorer. Missing identities may conceal additional goals belonging to known players.

## Penalty Share Observations

Highest observed penalty shares among exported top-10 players with at least five goals:
- Langeneke, BL2 2010: 5/6 = 83.33%.
- Mattuschka, BL2 2013: 6/12 = 50.00%.
- K. Karaman, BL2 2025: 4/8 = 50.00%.
- V. Grifo, BL1 2020: 4/9 = 44.44%.

These are individual player-level penalty shares. High percentages based on small goal totals should be interpreted cautiously.

## Interpretation

The analysis provides a validated player-level ranking of recorded, identifiable goal events.

BL1 has sufficiently high scorer identity coverage for comparatively strong descriptive interpretation. BL2 has substantial identity gaps in several seasons, so its affected rankings and penalty shares are provisional.

The penalty shares aggregated across the exported top-10 records are:
- BL1: 10.93%.
- BL2: 8.74%.

These figures describe the exported top-10 scorer records only. They are not the penalty share of all league goals.

## Deliverables

- top_10_scorers_per_season.csv
- season_top_scorers.csv
- analysis_07_top_scorers.sql
- analysis_07_export_audit.sql
- analysis_07_findings.sql
- analysis_07_id_zero_audit.sql

## Final Status

Ranking export and independent source reconciliation: PASS.

Interpretation status:
- BL1: comparatively reliable, subject to residual missing scorer identities.
- BL2: provisional in low-coverage seasons.
