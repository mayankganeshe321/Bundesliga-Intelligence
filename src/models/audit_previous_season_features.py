import getpass
import psycopg2
import pandas as pd

def main():
    password = getpass.getpass("PostgreSQL password: ")

    conn = psycopg2.connect(
        host="localhost",
        port=5432,
        database="bundesliga_intelligence",
        user="postgres",
        password=password
    )

    query = """
    WITH team_matches AS (
        SELECT
            league_shortcut,
            season_start_year,
            home_team_id AS team_id,
            home_goals_ft AS goals_scored,
            away_goals_ft AS goals_conceded
        FROM bundesliga.fact_match
        WHERE is_finished = TRUE

        UNION ALL

        SELECT
            league_shortcut,
            season_start_year,
            away_team_id AS team_id,
            away_goals_ft AS goals_scored,
            home_goals_ft AS goals_conceded
        FROM bundesliga.fact_match
        WHERE is_finished = TRUE
    ),
    season_profiles AS (
        SELECT
            league_shortcut,
            season_start_year,
            team_id,
            COUNT(*) AS played,
            SUM(goals_scored) AS goals_scored,
            SUM(goals_conceded) AS goals_conceded,
            AVG(goals_scored)::numeric AS avg_scored,
            AVG(goals_conceded)::numeric AS avg_conceded
        FROM team_matches
        GROUP BY league_shortcut, season_start_year, team_id
    ),
    current_teams AS (
        SELECT *
        FROM season_profiles
        WHERE season_start_year BETWEEN 2010 AND 2025
    )
    SELECT
        c.league_shortcut AS current_league,
        c.season_start_year AS current_season,
        c.team_id,
        t.team_name,
        c.played AS current_played,
        p.league_shortcut AS previous_league,
        p.season_start_year AS previous_season,
        p.played AS previous_played,
        p.goals_scored AS previous_goals_scored,
        p.goals_conceded AS previous_goals_conceded,
        ROUND(p.avg_scored, 4) AS previous_avg_scored,
        ROUND(p.avg_conceded, 4) AS previous_avg_conceded
    FROM current_teams c
    JOIN bundesliga.dim_team t
        ON t.team_id = c.team_id
    LEFT JOIN season_profiles p
        ON p.team_id = c.team_id
       AND p.season_start_year = c.season_start_year - 1
    ORDER BY
        c.league_shortcut,
        c.season_start_year,
        t.team_name;
    """

    try:
        cur = conn.cursor()
        cur.execute(query)

        columns = [desc[0] for desc in cur.description]
        df = pd.DataFrame(cur.fetchall(), columns=columns)

        df["has_previous_data"] = df["previous_season"].notna()
        df["league_changed"] = (
            df["has_previous_data"]
            & (df["current_league"] != df["previous_league"])
        )

        print("\n" + "=" * 78)
        print("LEAKAGE-FREE PREVIOUS-SEASON FEATURE AUDIT")
        print("=" * 78)

        summary = (
            df.groupby(["current_league", "current_season"])
            .agg(
                teams=("team_id", "count"),
                previous_data_available=("has_previous_data", "sum"),
                previous_data_missing=(
                    "has_previous_data",
                    lambda x: (~x).sum()
                ),
                cross_league_teams=("league_changed", "sum")
            )
            .reset_index()
        )

        print("\nSEASON-WISE COVERAGE")
        print(summary.to_string(index=False))

        print("\nOVERALL COVERAGE")
        print("Current team-season records:", len(df))
        print("Previous-season records found:", df["has_previous_data"].sum())
        print("Previous-season records missing:", (~df["has_previous_data"]).sum())
        print("Cross-league transitions:", df["league_changed"].sum())

        print("\nMISSING PREVIOUS-SEASON DATA")
        missing = df.loc[
            ~df["has_previous_data"],
            ["current_league", "current_season", "team_name"]
        ]
        print(missing.to_string(index=False) if not missing.empty else "None")

        print("\nCROSS-LEAGUE TEAM TRANSITIONS")
        transitions = df.loc[
            df["league_changed"],
            [
                "team_name", "previous_league", "previous_season",
                "current_league", "current_season", "previous_played"
            ]
        ]
        print(transitions.to_string(index=False) if not transitions.empty else "None")

        print("\nVALIDATION")
        print("Expected current team-season rows: 576")
        print("Actual current team-season rows:", len(df))
        print(
            "All current teams have 34 matches:",
            bool((df["current_played"] == 34).all())
        )

        print("\nAudit completed. No database tables were modified.")

    finally:
        conn.close()


if __name__ == "__main__":
    main()
