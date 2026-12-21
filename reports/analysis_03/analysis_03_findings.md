# Analysis 03 — Goal Distribution

## Scope
Bundesliga 1 and Bundesliga 2, seasons 2010–2025.
32 league-season records and 9,792 matches.

## Part A — Goals per Match
- Total full-time goals: 27,983.
- Every league-season contains 306 matches.
- Independent season-level audit: 32/32 PASS.
- No missing or negative full-time scores.
- Highest BL1 goals per match: 3.235 (2025).
- Lowest BL1 goals per match: 2.755 (2014).
- Highest BL2 goals per match: 3.095 (2023).
- Lowest BL2 goals per match: 2.487 (2016).

## Part B — Goal Events by 15-Minute Interval

| Interval | Events | Share of all events |
|---|---:|---:|
| 01–15 | 3,190 | 11.40% |
| 16–30 | 3,584 | 12.81% |
| 31–45 | 3,967 | 14.18% |
| 46–60 | 4,182 | 14.94% |
| 61–75 | 4,128 | 14.75% |
| 76–90 | 4,839 | 17.29% |

The 76–90 interval has the largest number of recorded goal events.

## Goal-Minute Data Quality
- Total recorded goal events: 27,983.
- Minutes 1–90: 23,890.
- Minutes 91–120: 731.
- Missing minute values: 3,361 (12.01%).
- Anomalous minute values: 1 (minute 901).
- Overtime-flagged events: 1,061.

The overtime flag is reported separately and is not assumed to be equivalent to stoppage time.

## Independent Validation
- Six regular-time buckets sum to 23,890.
- All classified categories sum to 27,983.
- Independent bucket audit: PASS.
- Season-wise full-time score audit: 32/32 PASS.

## Limitations
The previous goal-event reconciliation identified 368 matches (3.7582%) with event-count mismatches against full-time scores. Missing event metadata and incomplete event coverage mean that minute-based results describe recorded events, not necessarily every goal actually scored.

The single minute-901 record is excluded from timed buckets and retained as an anomaly.

## Status
VALIDATED WITH DATA-COVERAGE LIMITATIONS
