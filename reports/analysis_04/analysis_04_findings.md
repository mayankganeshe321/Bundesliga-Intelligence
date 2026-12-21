# Analysis 04 — Half-Time Lead and Full-Time Match Outcome

## Scope
- Bundesliga 1 and Bundesliga 2.
- Seasons 2010–2025.
- 9,792 finished matches.
- 4,896 matches per league.

## Data Coverage
All 9,792 matches contain both half-time and full-time scores.
- Missing half-time scores: 0.
- Missing full-time scores: 0.
- Half-time scores exceeding full-time scores: 0.

## Half-Time State vs Full-Time Result

### BL1
- Home leading: 78.71% home wins, 14.77% draws, 6.52% away wins.
- Half-time draw: 36.59% home wins, 37.22% draws, 26.19% away wins.
- Away leading: 71.08% away wins, 18.60% draws, 10.32% home wins.

### BL2
- Home leading: 76.33% home wins, 17.83% draws, 5.84% away wins.
- Half-time draw: 37.33% home wins, 36.72% draws, 25.95% away wins.
- Away leading: 65.68% away wins, 23.42% draws, 10.90% home wins.

## Overall Lead Conversion

Only matches where one team was leading at half-time are included.

### BL1
- Matches with a half-time leader: 3,002.
- Lead maintained as a win: 2,266 (75.48%).
- Lead lost into a draw: 492 (16.39%).
- Lead overturned into a defeat: 244 (8.13%).

### BL2
- Matches with a half-time leader: 2,742.
- Lead maintained as a win: 1,967 (71.74%).
- Lead lost into a draw: 555 (20.24%).
- Lead overturned into a defeat: 220 (8.02%).

## Interpretation
Teams leading at half-time won 75.48% of such matches in BL1 and 71.74% in BL2.

The observed lead-maintenance rate is higher in BL1 by 3.74 percentage points.

The probability of a lead being overturned into a defeat is similar in both leagues: 8.13% in BL1 and 8.02% in BL2.

A lost lead ending in a draw is not classified as a comeback win. A comeback win requires the team trailing at half-time to win at full-time.

These are historical descriptive frequencies, not causal estimates or guaranteed future probabilities.

## Independent Validation
- BL1: 3,002 classified matches; all outcome counts reconciled; PASS.
- BL2: 2,742 classified matches; all outcome counts reconciled; PASS.
- Both league audits passed.

## Status
VALIDATED
