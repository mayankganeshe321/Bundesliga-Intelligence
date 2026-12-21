import json
import pandas as pd
from pathlib import Path

RAW_DIR = Path("data/raw")
OUT_DIR = Path("data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

match_audit = []
event_issues = []

# --------------------------------------------------
# LOAD RAW MATCHES AND AUDIT GOAL EVENTS
# --------------------------------------------------

for file in sorted(RAW_DIR.glob("*.json")):
    with open(file, encoding="utf-8") as f:
        raw_matches = json.load(f)

    for match in raw_matches:
        match_id = match.get("matchID")
        goals = match.get("goals") or []

        results = match.get("matchResults") or []
        final_result = next(
            (
                r for r in results
                if r.get("resultName") == "Endergebnis"
                or r.get("resultTypeID") == 2
            ),
            None
        )

        ft1 = (final_result or {}).get("pointsTeam1")
        ft2 = (final_result or {}).get("pointsTeam2")

        ft_total = (
            int(ft1) + int(ft2)
            if ft1 is not None and ft2 is not None
            else None
        )

        valid_events = []
        missing_score_events = 0
        missing_minute_events = 0
        missing_scorer_events = 0
        missing_team_events = 0

        for original_order, goal in enumerate(goals):
            minute = goal.get("matchMinute")
            s1 = goal.get("scoreTeam1")
            s2 = goal.get("scoreTeam2")

            if minute is None:
                missing_minute_events += 1

            if not goal.get("goalGetterName"):
                missing_scorer_events += 1

            if goal.get("scoringTeamId") is None:
                missing_team_events += 1

            if s1 is None or s2 is None:
                missing_score_events += 1

            valid_events.append({
                "goal_id": goal.get("goalID"),
                "minute": minute,
                "score1": s1,
                "score2": s2,
                "original_order": original_order,
                "scoring_team": goal.get("scoringTeamId"),
                "scorer": goal.get("goalGetterName"),
            })

        # Stable chronological sorting.
        # Original order is retained for equal or missing minutes.
        valid_events.sort(
            key=lambda x: (
                x["minute"] is None,
                x["minute"] if x["minute"] is not None else 0,
                x["original_order"]
            )
        )

        valid_scores = [
            e for e in valid_events
            if e["score1"] is not None and e["score2"] is not None
        ]

        monotonic = True
        score_step_anomalies = 0

        previous_total = 0
        previous_s1 = 0
        previous_s2 = 0

        for event in valid_scores:
            s1 = int(event["score1"])
            s2 = int(event["score2"])
            current_total = s1 + s2

            if s1 < previous_s1 or s2 < previous_s2:
                monotonic = False
                score_step_anomalies += 1

            if current_total <= previous_total:
                monotonic = False
                score_step_anomalies += 1

            if current_total - previous_total > 1:
                score_step_anomalies += 1

            previous_s1 = s1
            previous_s2 = s2
            previous_total = current_total

        last_score_matches = None
        max_score_matches = None

        if ft1 is not None and ft2 is not None and valid_scores:
            last = valid_scores[-1]
            last_score_matches = (
                int(last["score1"]) == int(ft1)
                and int(last["score2"]) == int(ft2)
            )

            max_score_matches = (
                max(int(e["score1"]) for e in valid_scores) <= int(ft1)
                and max(int(e["score2"]) for e in valid_scores) <= int(ft2)
            )

        elif ft1 is not None and ft2 is not None and not goals:
            last_score_matches = (ft_total == 0)
            max_score_matches = (ft_total == 0)

        goal_count = len(goals)

        count_matches = (
            goal_count == ft_total
            if ft_total is not None else None
        )

        # --------------------------------------------------
        # CLASSIFY EACH MATCH
        # --------------------------------------------------

        if ft_total is None:
            status = "MISSING_FINAL_SCORE"

        elif goal_count == 0 and ft_total > 0:
            status = "GOAL_EVENTS_MISSING"

        elif missing_score_events > 0:
            status = "INCOMPLETE_GOAL_EVENT_METADATA"

        elif not monotonic:
            status = "CHRONOLOGICAL_SCORE_ANOMALY"

        elif last_score_matches is False:
            status = "LAST_EVENT_SCORE_DOES_NOT_MATCH_FT"

        elif count_matches is False:
            status = "PARTIAL_OR_EXTRA_GOAL_EVENT_COVERAGE"

        elif missing_minute_events or missing_scorer_events or missing_team_events:
            status = "INCOMPLETE_GOAL_METADATA"

        else:
            status = "RECONCILED"

        match_audit.append({
            "match_id": match_id,
            "league_shortcut": match.get("leagueShortcut"),
            "season_start_year": match.get("leagueSeason"),
            "is_finished": match.get("matchIsFinished"),
            "home_team": (match.get("team1") or {}).get("teamName"),
            "away_team": (match.get("team2") or {}).get("teamName"),
            "home_goals_ft": ft1,
            "away_goals_ft": ft2,
            "ft_total_goals": ft_total,
            "goal_event_count": goal_count,
            "valid_score_event_count": len(valid_scores),
            "missing_score_events": missing_score_events,
            "missing_minute_events": missing_minute_events,
            "missing_scorer_events": missing_scorer_events,
            "missing_scoring_team_events": missing_team_events,
            "goal_count_matches_ft": count_matches,
            "chronological_score_monotonic": monotonic,
            "score_step_anomalies": score_step_anomalies,
            "last_chronological_score_matches_ft": last_score_matches,
            "maximum_event_score_within_ft": max_score_matches,
            "quality_status": status
        })

        # --------------------------------------------------
        # EVENT-LEVEL ISSUES
        # --------------------------------------------------

        for event in valid_events:
            problems = []

            if event["minute"] is None:
                problems.append("MISSING_MINUTE")

            if event["score1"] is None or event["score2"] is None:
                problems.append("MISSING_CUMULATIVE_SCORE")

            if not event["scorer"]:
                problems.append("MISSING_SCORER")

            if event["scoring_team"] is None:
                problems.append("MISSING_SCORING_TEAM")

            if problems:
                event_issues.append({
                    "match_id": match_id,
                    "goal_id": event["goal_id"],
                    "original_event_order": event["original_order"],
                    "minute": event["minute"],
                    "issues": "; ".join(problems)
                })

# --------------------------------------------------
# DATAFRAME AND SUMMARY
# --------------------------------------------------

audit_df = pd.DataFrame(match_audit)
event_issues_df = pd.DataFrame(event_issues)

audit_df.to_csv(
    OUT_DIR / "final_goal_match_quality_audit.csv",
    index=False
)

event_issues_df.to_csv(
    OUT_DIR / "final_goal_event_issues.csv",
    index=False
)

status_summary = (
    audit_df.groupby(
        ["league_shortcut", "quality_status"],
        dropna=False
    )
    .size()
    .reset_index(name="match_count")
)

status_summary.to_csv(
    OUT_DIR / "final_goal_quality_status_summary.csv",
    index=False
)

season_summary = (
    audit_df.groupby(
        ["league_shortcut", "season_start_year"],
        dropna=False
    )
    .agg(
        matches=("match_id", "count"),
        goal_events=("goal_event_count", "sum"),
        reconciled_matches=(
            "quality_status",
            lambda x: (x == "RECONCILED").sum()
        ),
        missing_goal_matches=(
            "quality_status",
            lambda x: (x == "GOAL_EVENTS_MISSING").sum()
        ),
        anomaly_matches=(
            "quality_status",
            lambda x: x.isin([
                "CHRONOLOGICAL_SCORE_ANOMALY",
                "LAST_EVENT_SCORE_DOES_NOT_MATCH_FT"
            ]).sum()
        )
    )
    .reset_index()
)

season_summary.to_csv(
    OUT_DIR / "final_goal_quality_season_summary.csv",
    index=False
)

# --------------------------------------------------
# FINAL TERMINAL REPORT
# --------------------------------------------------

print("=" * 75)
print("FINAL GOAL DATA QUALITY AUDIT")
print("=" * 75)

print("\nTOTAL MATCHES:", len(audit_df))
print("TOTAL GOAL EVENTS:", audit_df["goal_event_count"].sum())
print("TOTAL EVENT-LEVEL ISSUES:", len(event_issues_df))

print("\nQUALITY STATUS:")
print(
    audit_df["quality_status"]
    .value_counts(dropna=False)
    .to_string()
)

print("\nRECONCILIATION BY LEAGUE:")
print(
    audit_df.groupby("league_shortcut").agg(
        matches=("match_id", "count"),
        goal_events=("goal_event_count", "sum"),
        reconciled=(
            "quality_status",
            lambda x: (x == "RECONCILED").sum()
        )
    ).to_string()
)

print("\nOUTPUT FILES:")
print("1. final_goal_match_quality_audit.csv")
print("2. final_goal_event_issues.csv")
print("3. final_goal_quality_status_summary.csv")
print("4. final_goal_quality_season_summary.csv")

print("\nRAW DATA MODIFIED: NO")
print("FACT GOAL MODIFIED: NO")
print("=" * 75)
