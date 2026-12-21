# Analysis 06 — Late Drama

## Objective
Identify goals scored after minute 85 that changed the match outcome, using fact_goal score snapshots and validating the resulting outcome against fact_match full-time scores.

## Dataset coverage
| League | Late goal events | Matches with late goals |
|---|---:|---:|
| BL1 | 1,561 | 1,388 |
| BL2 | 1,083 | 963 |
| Total | 2,644 | 2,351 |

## Qualifying event results
| League | Qualifying events | Distinct matches |
|---|---:|---:|
| BL1 | 496 | 495 |
| BL2 | 388 | 387 |
| Total | 884 | 882 |

## Qualification rules
An event qualifies when:
1. It occurs after minute 85.
2. A previous timed score snapshot exists.
3. The outcome changes between the previous and current snapshots.
4. The current snapshot outcome agrees with the authoritative full-time result.
5. The score transition is a single-goal increment.
6. No other goal is recorded in the same minute.
7. The match has no goal event with a missing minute.

## Important limitations
- Goal events are ordered by match_minute and goal_id. goal_id is only a deterministic tie-breaker; it does not establish the actual order of goals within the same minute.
- Matches with missing-minute goal events are excluded from the qualifying set because their chronological position cannot be established.
- The classification is based on recorded score snapshots, not independent video verification.
- A qualifying event is an observed outcome transition, not proof that the goal alone caused the final result.
- BL2 has substantially weaker minute coverage than BL1: 3,227 of 13,156 goal events have missing minutes, compared with 134 of 14,827 in BL1.

## Interpretation
The audit identifies 884 qualifying late-goal events across 882 matches under the stated rules. These represent recorded late score transitions that changed the outcome and remained consistent with the final result.

The results should not be interpreted as a complete census of all real-world late match-changing goals because missing-minute events and uncertain within-minute ordering limit temporal reconstruction.

## Evidence files
- all_late_goals_audit.txt
- late_result_change_candidates.csv
- raw_api_nine_matches.json
- analysis_06_final_qualifying_events.sql
- analysis_06_final_event_classification.sql
- analysis_06_late_goal_status_summary.sql
