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

    try:
        print("\n" + "=" * 75)
        print("LEAGUE-SEASON GOAL ENVIRONMENT")
        print("=" * 75)

        query1 = """
        SELECT
            league_shortcut,
            season_start_year,
            COUNT(*) AS matches,
            ROUND(AVG(home_goals_ft)::numeric, 4) AS avg_home_goals,
            ROUND(AVG(away_goals_ft)::numeric, 4) AS avg_away_goals,
            ROUND(AVG(home_goals_ft + away_goals_ft)::numeric, 4)
                AS avg_total_goals
        FROM bundesliga.fact_match
        WHERE is_finished = TRUE
        GROUP BY league_shortcut, season_start_year
        ORDER BY league_shortcut, season_start_year;
        """

        df1 = pd.read_sql_query(query1, conn)
        print(df1.to_string(index=False))

        print("\n" + "=" * 75)
        print("TEAM-SEASON GOAL PROFILES AND OPENING ELO")
        print("=" * 75)

        query2 = """
        WITH team_matches AS (
            SELECT
                league_shortcut,
                season_start_year,
                home_team_id AS team_id,
                home_goals_ft AS goals_scored,
                away_goals_ft AS goals_conceded,
                match_id,
                kickoff_utc
            FROM bundesliga.fact_match
            WHERE is_finished = TRUE

            UNION ALL

            SELECT
                league_shortcut,
                season_start_year,
                away_team_id AS team_id,
                away_goals_ft AS goals_scored,
                home_goals_ft AS goals_conceded,
                match_id,
                kickoff_utc
            FROM bundesliga.fact_match
            WHERE is_finished = TRUE
        ),
        profiles AS (
            SELECT
                league_shortcut,
                season_start_year,
                team_id,
                COUNT(*) AS played,
                ROUND(AVG(goals_scored)::numeric, 4) AS avg_scored,
                ROUND(AVG(goals_conceded)::numeric, 4) AS avg_conceded
            FROM team_matches
            GROUP BY league_shortcut, season_start_year, team_id
        ),
        opening_matches AS (
            SELECT
                league_shortcut,
                season_start_year,
                team_id,
                match_id,
                ROW_NUMBER() OVER (
                    PARTITION BY league_shortcut, season_start_year, team_id
                    ORDER BY kickoff_utc, match_id
                ) AS rn
            FROM team_matches
        ),
        opening_ratings AS (
            SELECT
                om.league_shortcut,
                om.season_start_year,
                om.team_id,
                e.rating_before AS opening_elo
            FROM opening_matches om
            JOIN bundesliga.elo_rating e
                ON e.match_id = om.match_id
               AND e.team_id = om.team_id
            WHERE om.rn = 1
        )
        SELECT
            p.league_shortcut,
            p.season_start_year,
            t.team_name,
            p.played,
            p.avg_scored,
            p.avg_conceded,
            ROUND(r.opening_elo::numeric, 2) AS opening_elo
        FROM profiles p
        JOIN bundesliga.dim_team t
            ON t.team_id = p.team_id
        LEFT JOIN opening_ratings r
            ON r.league_shortcut = p.league_shortcut
           AND r.season_start_year = p.season_start_year
           AND r.team_id = p.team_id
        ORDER BY
            p.league_shortcut,
            p.season_start_year,
            p.avg_scored DESC;
        """

        df2 = pd.read_sql_query(query2, conn)
        print(df2.to_string(index=False))

        print("\n" + "=" * 75)
        print("RECORD COUNTS")
        print("=" * 75)
        print("League-season rows:", len(df1))
        print("Team-season rows:", len(df2))
        print("Missing opening Elo:", df2["opening_elo"].isna().sum())

    finally:
        conn.close()


if __name__ == "__main__":
    main()
