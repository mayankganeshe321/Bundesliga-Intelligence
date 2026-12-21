import getpass
import psycopg2

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

try:
    with conn.cursor() as cur:

        print("\n========== BL1 2025/26 MATCHDAY AUDIT ==========")

        cur.execute("""
            SELECT
                matchday,
                COUNT(*) AS matches,
                COUNT(DISTINCT home_team_id) AS home_teams,
                COUNT(DISTINCT away_team_id) AS away_teams,
                MIN(kickoff_utc) AS first_kickoff,
                MAX(kickoff_utc) AS last_kickoff,
                COUNT(*) FILTER (
                    WHERE home_goals_ft IS NULL
                       OR away_goals_ft IS NULL
                ) AS missing_scores
            FROM bundesliga.fact_match
            WHERE league_shortcut = 'bl1'
              AND season_start_year = 2025
            GROUP BY matchday
            ORDER BY matchday NULLS LAST
        """)

        rows = cur.fetchall()

        print(
            f"{'Matchday':<12}"
            f"{'Matches':<10}"
            f"{'Home teams':<13}"
            f"{'Away teams':<13}"
            f"{'Missing scores':<16}"
        )

        for row in rows:
            print(
                f"{str(row[0]):<12}"
                f"{row[1]:<10}"
                f"{row[2]:<13}"
                f"{row[3]:<13}"
                f"{row[6]:<16}"
            )

        print("\n========== ALL BL1 SEASON MATCHDAY COUNTS ==========")

        cur.execute("""
            SELECT
                season_start_year,
                COUNT(DISTINCT matchday) AS distinct_matchdays,
                COUNT(*) FILTER (WHERE matchday IS NULL) AS null_matchdays,
                MIN(matchday) AS first_matchday,
                MAX(matchday) AS last_matchday,
                COUNT(*) AS total_matches
            FROM bundesliga.fact_match
            WHERE league_shortcut = 'bl1'
            GROUP BY season_start_year
            ORDER BY season_start_year
        """)

        for row in cur.fetchall():
            print(row)

finally:
    conn.close()
