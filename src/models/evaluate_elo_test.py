import getpass
import psycopg2
from collections import defaultdict

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "bundesliga_intelligence",
    "user": "postgres",
}

K_FACTOR = 15.0
HOME_ADVANTAGE = 60.0
INITIAL_RATING = 1500.0
ELO_SCALE = 400.0

CANONICAL_MAP = {
    123: 175,
    4437: 398,
    1067: 66,
}


def canonical(team_id):
    return CANONICAL_MAP.get(team_id, team_id)


def expected_score(home, away):
    difference = home + HOME_ADVANTAGE - away
    return 1 / (1 + 10 ** (-difference / ELO_SCALE))


def goal_multiplier(difference):
    d = abs(difference)

    if d <= 1:
        return 1.0
    if d == 2:
        return 1.5

    return (11 + d) / 8


def main():
    password = getpass.getpass("PostgreSQL password: ")

    conn = psycopg2.connect(
        **DB_CONFIG,
        password=password,
    )

    try:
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
                  AND season_start_year BETWEEN 2010 AND 2025
                ORDER BY kickoff_utc, match_id
            """)
            matches = cur.fetchall()

            cur.execute("""
                SELECT season_start_year, league_shortcut,
                       home_team_id AS team_id
                FROM bundesliga.fact_match
                WHERE season_start_year BETWEEN 2009 AND 2025

                UNION

                SELECT season_start_year, league_shortcut,
                       away_team_id AS team_id
                FROM bundesliga.fact_match
                WHERE season_start_year BETWEEN 2009 AND 2025
            """)
            team_rows = cur.fetchall()

    finally:
        conn.close()

    seasons = defaultdict(set)

    for year, league, team_id in team_rows:
        seasons[(year, league)].add(canonical(team_id))

    grouped = defaultdict(list)

    for match in matches:
        grouped[match[3]].append(match)

    ratings = defaultdict(lambda: INITIAL_RATING)
    started = set()

    test_squared_error = 0.0
    baseline_squared_error = 0.0
    test_count = 0

    historical_home_score = 0.0
    historical_count = 0

    for kickoff in sorted(grouped):
        batch = grouped[kickoff]
        year = batch[0][1]

        if year not in started:
            if year >= 2011:
                promoted = (
                    seasons[(year - 1, "bl2")]
                    & seasons[(year, "bl1")]
                )

                incumbents = (
                    seasons[(year - 1, "bl1")]
                    & seasons[(year, "bl1")]
                )

                if incumbents:
                    average = sum(
                        ratings[team]
                        for team in incumbents
                    ) / len(incumbents)

                    for team in promoted:
                        ratings[team] = average

            started.add(year)

        pending = defaultdict(float)

        batch_actuals = []

        for match in batch:
            (
                match_id, season, league, match_time,
                raw_home, raw_away, hg, ag
            ) = match

            home = canonical(raw_home)
            away = canonical(raw_away)

            if home == away:
                raise ValueError(f"Same team in match {match_id}")

            prediction = expected_score(
                ratings[home],
                ratings[away],
            )

            actual = (
                1.0 if hg > ag
                else 0.0 if hg < ag
                else 0.5
            )

            if season >= 2019:
                baseline = (
                    historical_home_score / historical_count
                    if historical_count else 0.5
                )

                test_squared_error += (actual - prediction) ** 2
                baseline_squared_error += (actual - baseline) ** 2
                test_count += 1

            batch_actuals.append(actual)

            change = (
                K_FACTOR
                * goal_multiplier(hg - ag)
                * (actual - prediction)
            )

            pending[home] += change
            pending[away] -= change

        for team, change in pending.items():
            ratings[team] += change

        historical_home_score += sum(batch_actuals)
        historical_count += len(batch_actuals)

    print("\n========== UNTOUCHED TEST RESULTS ==========")
    print("Test seasons: 2019–2025")
    print("Test matches:", test_count)
    print("Frozen K-factor:", K_FACTOR)
    print("Frozen home advantage:", HOME_ADVANTAGE)

    print(
        "Elo expected-score MSE:",
        round(test_squared_error / test_count, 8)
    )

    print(
        "Historical baseline MSE:",
        round(baseline_squared_error / test_count, 8)
    )

    improvement = (
        (baseline_squared_error - test_squared_error)
        / baseline_squared_error * 100
    )

    print("Relative MSE improvement (%):", round(improvement, 4))


if __name__ == "__main__":
    main()
