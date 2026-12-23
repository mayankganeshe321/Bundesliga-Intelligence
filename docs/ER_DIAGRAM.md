# Entity Relationship Diagram

```mermaid
erDiagram
    dim_league ||--o{ fact_match : contains
    dim_team ||--o{ fact_match : home_team
    dim_team ||--o{ fact_match : away_team
    dim_venue ||--o{ fact_match : venue
    fact_match ||--o{ fact_goal : goal_events
    fact_match ||--o{ elo_rating : team_history
    dim_team ||--o{ elo_rating : rated_team
    dim_team ||--o{ table_validation : standing_team
    dim_team ||--o{ sim_results : race_team
    etl_run_log ||--o{ dq_results : run_results

    dim_league {
        varchar league_shortcut PK
        varchar league_name
    }
    dim_team {
        int team_id PK
        varchar team_name
    }
    dim_venue {
        int venue_id PK
        varchar stadium
        varchar city
    }
    fact_match {
        int match_id PK
        varchar league_shortcut FK
        smallint season_start_year
        smallint matchday
        timestamptz kickoff_utc
        int home_team_id FK
        int away_team_id FK
        smallint home_goals_ft
        smallint away_goals_ft
    }
    fact_goal {
        int goal_id PK
        int match_id FK
        smallint match_minute
        int scorer_id
    }
    elo_rating {
        bigint elo_id PK
        int match_id FK
        int team_id FK
        numeric rating_before
        numeric rating_after
    }
```
