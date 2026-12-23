# Bundesliga Match Intelligence — Findings

## 1. Data coverage and source quality

The verified warehouse contains 32 league-seasons: Bundesliga and 2.
Bundesliga, 2010–2025 inclusive. Each season has 306 finished matches, for
9,792 matches total; the raw validator passed all 32 season files. The
warehouse also contains 27,983 goal events, 55 teams, 274 venues and 576
official-table comparison rows.

OpenLigaDB does not provide official-table rows for 18 BL2 2010 team entries.
The remaining available official points match the rebuilt values; no
points-difference exception was found. Data-quality checks document expected
source gaps rather than hiding them: attendance is absent for 7,220 matches,
venue is absent for 6,108, scorer-team data for 220 goal events, goal-event
counts disagree with final scores for 368 matches (3.76%), and the final goal
score state differs from the match result for 282 matches. These are WARN
findings, not warehouse-integrity failures.

## 2. Analytical findings

- The lowest Bundesliga home-win rate in the loaded seasons occurred in
  2024/25: 38.56% (118 of 306 matches).
- Bundesliga home-win rates were 40.20% in 2019/20, 42.16% in 2020/21 and
  46.73% in 2021/22. Recorded mean attendance was 4,543 in 2020/21, compared
  with 41,984 and 23,000 in the surrounding seasons. This is an attendance
  proxy, not proof that every match had zero spectators.
- Rebuilt standings are ranked by points, goal difference and goals scored.
  Official points matched for every available official-table row.
- Goal events are retained as source records, including inconsistent
  score-state sequences; the reconciliation table makes those records
  queryable instead of silently adjusting final scores.

The analytical SQL file includes home advantage, halftime and comeback
analysis, scoring-time distributions, team streaks, Elo leaders, promotion
analysis and the query-plan experiment.

## 3. Model methodology and held-out results

The Elo/Davidson rating parameters are fitted on seasons 2010–2018 and tested
on 2019–2025, ordered by kickoff so a match prediction uses ratings from
before its outcome. The fitted Elo parameters were K = 14 and home advantage
= 60 rating points. The held-out test contains 4,284 matches; training
contains 5,508.

| Model | Test Brier (lower is better) | Test log loss (lower is better) | Test accuracy |
|---|---:|---:|---:|
| Elo + Davidson | 0.617485 | 1.029123 | 47.782% |
| Historical baseline | 0.650575 | 1.074947 | 43.371% |

The Elo model improves all three reported test metrics over the historical
baseline. Backtest metrics are predictive evaluation, not a guarantee of
future results. The Poisson score model is trained separately and used by the
match-prediction page; the Monte Carlo title-race outputs are simulations,
not observed probabilities.

The test-window reliability diagram uses ten equal-width probability bins per
outcome. Weighted mean absolute calibration gaps were 0.0095 for away wins,
0.0069 for draws and 0.0215 for home wins. Sparse high-probability bins have
small sample counts, so the aggregate gaps are more representative than any
single extreme bin.

## 4. Pipeline and data-quality validation

The full pipeline completed successfully on 2026-12-22. Its latest run logged
schema initialization, extraction, raw validation, transformation, processed
validation, core load, model/simulation persistence, quality checks and mart
refresh as separate ETL steps. All 32 raw season files passed validation.
Warehouse counts after the run include 9,792 matches, 27,983 goals, 19,584
Elo match-team rows, 9,792 backtest predictions and 2,448 simulated
team-matchday rows (10,000 simulation runs per target snapshot).

The latest DQ result set contains 47 checks: 39 ERROR-severity rules all
passed, while 6 of 8 WARN rules report documented source-quality findings.
There were no ERROR failures, so the standings and Elo marts refreshed.

## 5. Query-plan measurement

The rolling last-five-match-points query was compared on the local PostgreSQL
warehouse with index and bitmap scans disabled versus the normal planner with
the supporting indexes available. The measured execution times were 18.335 ms
and 19.394 ms respectively. PostgreSQL chose sequential scans in both plans
because the warehouse is small (9,792 matches) and the team-match view expands
home and away rows. The indexes therefore show no measurable speedup on this
dataset; in the most recent run, the two plans took 15.704 ms and 15.244 ms.
This result is recorded as-is rather than presented as an improvement.

## 6. Reproduction

Run `python -m src.pipeline --mode full` to rebuild from cached raw JSON and
refresh the database, models, DQ report and marts. Run `python -m pytest -q`
for the project test suite. The Streamlit Data Health page exposes current DQ
results and per-step ETL history.
