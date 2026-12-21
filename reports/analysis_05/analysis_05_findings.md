# Analysis 05 — Biggest Comebacks from a 2+ Goal Half-time Deficit

## Scope
- Competitions: Bundesliga 1 and Bundesliga 2.
- Seasons: 2010–2025.
- Matches: 9,792.
- Half-time and full-time score coverage: 100%.

## Definition
A comeback candidate is a finished match where one team was behind by at least two goals at half-time.

- COMEBACK_WIN: the trailing team wins at full-time.
- COMEBACK_DRAW: the trailing team draws at full-time.
- COMEBACK_LOSS: the trailing team loses at full-time.

Comeback win and comeback draw are separate outcomes.

## Outcome Distribution

| League | Candidates | Comeback wins | Comeback draws | Comeback losses |
|---|---:|---:|---:|---:|
| BL1 | 924 | 19 | 58 | 847 |
| BL2 | 735 | 22 | 46 | 667 |
| Total | 1,659 | 41 | 104 | 1,514 |

## Comeback Win Rates

- BL1: 19 / 924 = 2.06%.
- BL2: 22 / 735 = 2.99%.

These are descriptive historical frequencies. The difference does not establish statistical significance or causation.

## Largest Comeback Win

FC Bayern München vs 1. FSV Mainz 05

- Date: 25 April 2026.
- Half-time, home-away score: 3–0.
- Full-time, home-away score: 3–4.
- Bayern recovered from a three-goal deficit and won.
- Match ID: 77528.
- League: BL1.

This is the largest observed comeback win in the dataset: 3 goals.

## Largest Comeback Draw

FC Schalke 04 vs Borussia Dortmund

- Date: 25 November 2017.
- Half-time, home-away score: 4–0.
- Full-time, home-away score: 4–4.
- Schalke recovered from a four-goal deficit and drew.
- Match ID: 45545.
- League: BL1.

This is the largest observed comeback draw in the dataset: 4 goals.

## Bundesliga 2 — Maximum Comeback Draw

Three matches share the maximum three-goal comeback-draw deficit:

| Season | Match ID | Match | Half-time | Full-time |
|---|---:|---|---:|---:|
| 2013 | 24305 | Karlsruher SC vs FSV Frankfurt | 3–0 | 3–3 |
| 2019 | 55616 | VfL Bochum vs SV Wehen Wiesbaden | 0–3 | 3–3 |
| 2022 | 63722 | 1. FC Heidenheim vs Hamburger SV | 3–0 | 3–3 |

Scores are shown in home-away order.

## Independent Validation

| Metric | BL1 | BL2 |
|---|---:|---:|
| Candidate matches | 924 | 735 |
| Comeback wins | 19 | 22 |
| Comeback draws | 58 | 46 |
| Comeback losses | 847 | 667 |
| Classified total | 924 | 735 |
| Maximum win deficit | 3 | 2 |
| Maximum draw deficit | 4 | 3 |
| Audit status | PASS | PASS |

The independent audit classifies the full-time result from the perspective of the team that was trailing at half-time.

## Audit Methodology Correction

An initial independent audit query classified outcomes from the perspective of the half-time leading team. This inverted comeback wins and losses.

The query was corrected to evaluate the trailing team's full-time result. The corrected independent audit matches the expected outcome counts and maximum deficits for both leagues.

The raw records for the two overall maximum-comeback matches were also inspected directly in fact_match to verify team identity and home-away score orientation.

## Interpretation

- Recovering from a 2+ goal half-time deficit to win is rare in both leagues.
- BL2 has a higher observed comeback-win rate than BL1: 2.99% versus 2.06%.
- BL1's largest comeback draw involved a four-goal deficit.
- BL2's largest comeback draw involved a three-goal deficit, shared by three matches.
- A comeback draw must not be described as a comeback win.

## Status

VALIDATED — BL1 and BL2 independent audits both PASS.
