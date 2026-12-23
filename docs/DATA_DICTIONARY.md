# Data Dictionary

| Table | Key columns | Purpose |
|---|---|---|
| `dim_league` | `league_shortcut` | Bundesliga league metadata |
| `dim_team` | `team_id` | Club identity, name and badge |
| `dim_venue` | `venue_id` | Stadium and city dimension |
| `fact_match` | `match_id` | Match scores, kickoff, venue and attendance |
| `fact_goal` | `goal_id` | Individual goal events |
| `table_validation` | league, season, team | Official versus rebuilt standing |
| `elo_rating` | match and team | Pre-match and post-match Elo history |
| `sim_results` | league, season, matchday, team | Monte Carlo race probabilities |
| `etl_run_log` | `run_id` | Pipeline step execution history |
| `dq_results` | `check_id` | Data-quality outcomes per run |

The primary analytical grain is one match in `fact_match`. `fact_team_match`
is a view that exposes each match twice, once per team, for form and streak
analysis.

## Key constraints

- `fact_match.home_team_id <> fact_match.away_team_id`
- Match fixtures are unique by league, season, home team and away team.
- Match and goal IDs originate from OpenLigaDB.
- Finished matches must contain full-time scores.
