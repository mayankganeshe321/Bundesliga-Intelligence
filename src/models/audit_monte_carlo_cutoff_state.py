import getpass
import psycopg2

LEAGUE = "bl1"
SEASON = 2025
CUTOFF = 24

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    database="bundesliga_intelligence",
    user="postgres",
    password=getpass.getpass("PostgreSQL password: ")
)

try:
    with conn.cursor() as cur:

        print("\n========== FIXTURE CUTOFF AUDIT ==========")

        cur.execute("""
            SELECT
                COUNT(*) FILTER (WHERE matchday <= %s),
                COUNT(*) FILTER (WHERE matchday > %s),
                COUNT(DISTINCT home_team_id) +
                COUNT(DISTINCT away_team_id)
            FROM bundesliga.fact_match
            WHERE league_shortcut = %s
              AND season_start_year = %s
        """, (CUTOFF, CUTOFF, LEAGUE, SEASON))

        print("Completed matches through cutoff:", cur.fetchone()[0])

        cur.execute("""
            SELECT COUNT(*)
            FROM bundesliga.fact_match
            WHERE league_shortcut = %s
              AND season_start_year = %s
              AND matchday > %s
        """, (LEAGUE, SEASON, CUTOFF))

        print("Remaining fixtures:", cur.fetchone()[0])

        print("\n========== CURRENT STANDINGS + CUTOFF ELO ==========")

        cur.execute("""
            WITH season_teams AS (
                SELECT home_team_id AS team_id
                FROM bundesliga.fact_match
                WHERE league_shortcut = %s
                  AND season_start_year = %s

                UNION

                SELECT away_team_id AS team_id
                FROM bundesliga.fact_match
                WHERE league_shortcut = %s
                  AND season_start_year = %s
            ),

            team_results AS (
                SELECT
                    team_id,
                    SUM(points) AS points,
                    SUM(goals_for) AS goals_for,
                    SUM(goals_against) AS goals_against,
                    SUM(wins) AS wins,
                    SUM(draws) AS draws,
                    SUM(losses) AS losses
                FROM (
                    SELECT
                        home_team_id AS team_id,
                        CASE
                            WHEN home_goals_ft > away_goals_ft THEN 3
                            WHEN home_goals_ft = away_goals_ft THEN 1
                            ELSE 0
                        END AS points,
                        home_goals_ft AS goals_for,
                        away_goals_ft AS goals_against,
                        CASE WHEN home_goals_ft > away_goals_ft
                             THEN 1 ELSE 0 END AS wins,
                        CASE WHEN home_goals_ft = away_goals_ft
                             THEN 1 ELSE 0 END AS draws,
                        CASE WHEN home_goals_ft < away_goals_ft
                             THEN 1 ELSE 0 END AS losses
                    FROM bundesliga.fact_match
                    WHERE league_shortcut = %s
                      AND season_start_year = %s
                      AND matchday <= %s

                    UNION ALL

                    SELECT
                        away_team_id AS team_id,
                        CASE
                            WHEN away_goals_ft > home_goals_ft THEN 3
                            WHEN away_goals_ft = home_goals_ft THEN 1
                            ELSE 0
                        END AS points,
                        away_goals_ft AS goals_for,
                        home_goals_ft AS goals_against,
                        CASE WHEN away_goals_ft > home_goals_ft
                             THEN 1 ELSE 0 END AS wins,
                        CASE WHEN away_goals_ft = home_goals_ft
                             THEN 1 ELSE 0 END AS draws,
                        CASE WHEN away_goals_ft < home_goals_ft
                             THEN 1 ELSE 0 END AS losses
                    FROM bundesliga.fact_match
                    WHERE league_shortcut = %s
                      AND season_start_year = %s
                      AND matchday <= %s
                ) results
                GROUP BY team_id
            ),

            latest_elo AS (
                SELECT DISTINCT ON (e.team_id)
                    e.team_id,
                    e.rating_after,
                    f.matchday AS last_elo_matchday,
                    f.match_id AS last_elo_match_id
                FROM bundesliga.elo_rating e
                JOIN bundesliga.fact_match f
                  ON f.match_id = e.match_id
                WHERE f.league_shortcut = %s
                  AND f.season_start_year = %s
                  AND f.matchday <= %s
                ORDER BY
                    e.team_id,
                    f.matchday DESC,
                    f.kickoff_utc DESC,
                    f.match_id DESC
            )

            SELECT
                t.team_id,
                t.team_name,
                COALESCE(r.points, 0),
                COALESCE(r.wins, 0),
                COALESCE(r.draws, 0),
                COALESCE(r.losses, 0),
                COALESCE(r.goals_for, 0),
                COALESCE(r.goals_against, 0),
                COALESCE(r.goals_for, 0) -
                    COALESCE(r.goals_against, 0) AS goal_difference,
                le.rating_after,
                le.last_elo_matchday
            FROM season_teams st
            JOIN bundesliga.dim_team t
              ON t.team_id = st.team_id
            LEFT JOIN team_results r
              ON r.team_id = st.team_id
            LEFT JOIN latest_elo le
              ON le.team_id = st.team_id
            ORDER BY
                COALESCE(r.points, 0) DESC,
                COALESCE(r.goals_for, 0) -
                    COALESCE(r.goals_against, 0) DESC,
                COALESCE(r.goals_for, 0) DESC
        """, (
            LEAGUE, SEASON,
            LEAGUE, SEASON,
            LEAGUE, SEASON, CUTOFF,
            LEAGUE, SEASON, CUTOFF,
            LEAGUE, SEASON, CUTOFF
        ))

        rows = cur.fetchall()

        print(
            f"{'ID':<8}{'Team':<34}{'Pts':<6}"
            f"{'W':<5}{'D':<5}{'L':<5}"
            f"{'GF':<6}{'GA':<6}{'GD':<7}"
            f"{'Elo':<14}{'Elo MD':<8}"
        )

        for row in rows:
            team_id, name, points, wins, draws, losses, gf, ga, gd, elo, elo_md = row

            print(
                f"{team_id:<8}{name[:32]:<34}{points:<6}"
                f"{wins:<5}{draws:<5}{losses:<5}"
                f"{gf:<6}{ga:<6}{gd:<7}"
                f"{str(elo):<14}{str(elo_md):<8}"
            )

        missing_elo = sum(1 for row in rows if row[9] is None)

        print("\nTeams found:", len(rows))
        print("Teams missing cutoff Elo:", missing_elo)

finally:
    conn.close()
