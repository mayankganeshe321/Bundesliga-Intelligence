import getpass
import math
import psycopg2
from collections import defaultdict

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

INITIAL_RATING = 1500.0
ELO_SCALE = 400.0
TRAIN_END_YEAR = 2018

K_VALUES = range(5, 51, 5)
HOME_ADVANTAGE_VALUES = range(0, 151, 5)

CANONICAL_MAP = {
    123: 175,
    4437: 398,
    1067: 66,
}


def canonical(team_id):
    return CANONICAL_MAP.get(team_id, team_id)


def goal_difference_multiplier(goal_difference):
    d = abs(goal_difference)

    if d <= 1:
        return 1.0
    if d == 2:
        return 1.5

    return (11 + d) / 8


def expected_home_score(home_rating, away_rating, home_advantage):
    difference = home_rating + home_advantage - away_rating
    return 1.0 / (1.0 + 10 ** (-difference / ELO_SCALE))


def fetch_data(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                match_id,
                season_start_year,
                league_shortcut,
                kickoff_utc,
                home_team_id,
                away_team_id,
                home_goals_ft,
                away_goals_ft
            FROM bundesliga.fact_match
            WHERE is_finished IS TRUE
              AND home_goals_ft IS NOT NULL
              AND away_goals_ft IS NOT NULL
              AND season_start_year BETWEEN 2010 AND 2018
            ORDER BY kickoff_utc, match_id
        """)
        matches = cur.fetchall()

        cur.execute("""
            SELECT DISTINCT
                season_start_year,
                league_shortcut,
                home_team_id AS team_id
            FROM bundesliga.fact_match
            WHERE season_start_year BETWEEN 2009 AND 2018

            UNION

            SELECT DISTINCT
                season_start_year,
                league_shortcut,
                away_team_id AS team_id
            FROM bundesliga.fact_match
            WHERE season_start_year BETWEEN 2009 AND 2018
        """)
        team_seasons = cur.fetchall()

    return matches, team_seasons


def build_promotions(team_seasons):
    seasons = defaultdict(set)

    for year, league, team_id in team_seasons:
        seasons[(year, league)].add(canonical(team_id))

    promotions = {}

    for year in range(2011, TRAIN_END_YEAR + 1):
        previous_bl2 = seasons[(year - 1, "bl2")]
        current_bl1 = seasons[(year, "bl1")]

        promotions[year] = previous_bl2 & current_bl1

    return promotions, seasons


def run_model(matches, promotions, seasons, k_factor, home_advantage):
    ratings = defaultdict(lambda: INITIAL_RATING)
    total_squared_error = 0.0
    prediction_count = 0

    grouped = defaultdict(list)

    for match in matches:
        grouped[match[3]].append(match)

    years_started = set()

    for kickoff in sorted(grouped):
        batch = grouped[kickoff]
        year = batch[0][1]

        if year not in years_started:
            if year >= 2011:
                promoted = promotions.get(year, set())

                incumbents = (
                    seasons[(year - 1, "bl1")]
                    & seasons[(year, "bl1")]
                )

                incumbent_ratings = [
                    ratings[team_id]
                    for team_id in incumbents
                ]

                if incumbent_ratings:
                    league_average = (
                        sum(incumbent_ratings)
                        / len(incumbent_ratings)
                    )

                    for team_id in promoted:
                        ratings[team_id] = league_average

            years_started.add(year)

        pending_updates = defaultdict(float)

        for match in batch:
            (
                match_id,
                season_year,
                league,
                match_time,
                raw_home_id,
                raw_away_id,
                home_goals,
                away_goals,
            ) = match

            home_id = canonical(raw_home_id)
            away_id = canonical(raw_away_id)

            if home_id == away_id:
                raise ValueError(
                    f"Same canonical team in match {match_id}"
                )

            home_before = ratings[home_id]
            away_before = ratings[away_id]

            expected = expected_home_score(
                home_before,
                away_before,
                home_advantage,
            )

            if home_goals > away_goals:
                actual = 1.0
            elif home_goals < away_goals:
                actual = 0.0
            else:
                actual = 0.5

            error = actual - expected
            total_squared_error += error * error
            prediction_count += 1

            multiplier = goal_difference_multiplier(
                home_goals - away_goals
            )

            change = k_factor * multiplier * error

            pending_updates[home_id] += change
            pending_updates[away_id] -= change

        # Simultaneous matches use the same pre-kickoff ratings.
        for team_id, change in pending_updates.items():
            ratings[team_id] += change

    mse = total_squared_error / prediction_count

    return mse, prediction_count


def main():
    password = getpass.getpass("PostgreSQL password: ")

    conn = psycopg2.connect(
        **DB_CONFIG,
        password=password,
    )

    try:
        matches, team_seasons = fetch_data(conn)
    finally:
        conn.close()

    promotions, seasons = build_promotions(team_seasons)

    print("\n========== TRAINING DATA ==========")
    print("Matches:", len(matches))
    print("Training seasons: 2010–2018")
    print("K candidates:", list(K_VALUES))
    print("Home advantage candidates:", list(HOME_ADVANTAGE_VALUES))

    results = []

    total = len(K_VALUES) * len(HOME_ADVANTAGE_VALUES)
    completed = 0

    for k in K_VALUES:
        for ha in HOME_ADVANTAGE_VALUES:
            mse, count = run_model(
                matches,
                promotions,
                seasons,
                k,
                ha,
            )

            results.append((mse, k, ha))
            completed += 1

        print(f"Completed K={k} | {completed}/{total} combinations")

    results.sort()

    print("\n========== TOP 10 PARAMETER COMBINATIONS ==========")

    for rank, (mse, k, ha) in enumerate(results[:10], 1):
        print(
            f"{rank}. K={k:2d} | "
            f"Home Advantage={ha:3d} | "
            f"Training MSE={mse:.8f}"
        )

    best_mse, best_k, best_ha = results[0]

    print("\n========== SELECTED TRAINING PARAMETERS ==========")
    print("Best K-factor:", best_k)
    print("Best Home Advantage:", best_ha)
    print("Training MSE:", round(best_mse, 8))
    print("Training matches:", count)
    print("Test seasons used: NONE")


if __name__ == "__main__":
    main()
