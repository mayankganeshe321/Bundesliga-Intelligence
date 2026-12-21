# SQL Analysis 06 — Query Performance Evaluation

## Objective
Evaluate the performance of Analysis 02 rolling five-match form query
using EXPLAIN ANALYZE, before and after adding indexes.

## Baseline
- Execution time: 102.730 ms
- Rows returned: 19,584
- Access method: Sequential scans on both branches of fact_match.
- Sorting was required before window calculations.

## Index experiment

Two indexes were temporarily created:

1. idx_match_rolling_home
   (league_shortcut, season_start_year, home_team_id,
    kickoff_utc, matchday, match_id)
   INCLUDE (home_goals_ft, away_goals_ft)

2. idx_match_rolling_away
   (league_shortcut, season_start_year, away_team_id,
    kickoff_utc, matchday, match_id)
   INCLUDE (home_goals_ft, away_goals_ft)

ANALYZE was executed after index creation.

## After-index execution
- Execution time: 98.312 ms
- Rows returned: 19,584
- Access method: PostgreSQL continued to use sequential scans.
- The newly created indexes were not selected by the query planner.

## Interpretation

The measured execution time was approximately 4.30% lower after
the index experiment. However, because PostgreSQL did not use either
new index, this difference cannot be attributed to the indexes.
It may reflect normal execution variability.

The experiment demonstrates that adding indexes does not
necessarily improve a query that processes the complete dataset.
For this workload, PostgreSQL preferred sequential scans.

Both experimental indexes were dropped after the evaluation.
The original indexes were retained.

## Conclusion

The before-and-after EXPLAIN ANALYZE experiment was completed.
No verified index-driven performance improvement was demonstrated.
The observed execution plans and timings should be reported honestly.
