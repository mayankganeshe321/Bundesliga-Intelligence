import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from src.transform.transform_goals import (
    load_raw_matches,
    extract_goal_data,
    validate_goal_ids,
    reconcile_matches,
    validate_foreign_keys,
    build_summary,
    transform_goals,
)


def make_goal(goal_id, scoring_team, score1, score2):
    return {
        "goalID": goal_id,
        "scoringTeamId": scoring_team,
        "goalGetterID": 100,
        "goalGetterName": "Test Player",
        "matchMinute": 25,
        "scoreTeam1": score1,
        "scoreTeam2": score2,
        "isPenalty": False,
        "isOwnGoal": False,
        "isOvertime": False,
        "comment": None,
    }


def make_match(match_id=1, goals=None, ft1=1, ft2=0):
    return {
        "matchID": match_id,
        "leagueShortcut": "bl1",
        "leagueSeason": 2020,
        "matchIsFinished": True,
        "team1": {"teamId": 10},
        "team2": {"teamId": 20},
        "goals": goals or [],
        "matchResults": [
            {
                "resultName": "Endergebnis",
                "resultTypeID": 2,
                "pointsTeam1": ft1,
                "pointsTeam2": ft2,
            }
        ],
    }


def write_json(directory, filename, data):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_load_raw_matches_reads_sorted_json_files(tmp_path):
    write_json(tmp_path, "b.json", [make_match(2)])
    write_json(tmp_path, "a.json", [make_match(1)])

    matches = load_raw_matches(tmp_path)

    assert [match["matchID"] for match in matches] == [1, 2]


def test_load_raw_matches_raises_when_no_json_files(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_raw_matches(tmp_path)


def test_load_raw_matches_rejects_non_list_json(tmp_path):
    write_json(tmp_path, "invalid.json", {"matchID": 1})

    with pytest.raises(ValueError, match="Expected a JSON list"):
        load_raw_matches(tmp_path)


def test_extract_goal_data_preserves_goal_fields():
    goal = make_goal(101, 10, 1, 0)
    goal["comment"] = "  Test comment  "
    matches = [make_match(goals=[goal])]

    goals_df, matches_df, issues = extract_goal_data(matches)

    assert len(goals_df) == 1
    assert goals_df.iloc[0]["goal_id"] == 101
    assert goals_df.iloc[0]["scoring_team_id"] == 10
    assert goals_df.iloc[0]["goal_getter_name"] == "Test Player"
    assert goals_df.iloc[0]["comment"] == "Test comment"
    assert str(goals_df["goal_id"].dtype) == "Int64"
    assert matches_df.iloc[0]["home_goals_ft"] == 1
    assert issues == []


def test_extract_goal_data_detects_invalid_scoring_team():
    goal = make_goal(101, 999, 1, 0)

    _, _, issues = extract_goal_data(
        [make_match(goals=[goal])]
    )

    assert any(
        issue["issue"] == "SCORING_TEAM_NOT_IN_MATCH"
        for issue in issues
    )


def test_extract_goal_data_detects_score_sequence_mismatch():
    goal = make_goal(101, 10, 2, 0)

    _, _, issues = extract_goal_data(
        [make_match(goals=[goal], ft1=2)]
    )

    assert any(
        issue["issue"] == "GOAL_SCORE_SEQUENCE_MISMATCH"
        for issue in issues
    )


def test_validate_goal_ids_detects_duplicates_and_missing_ids():
    matches = [
        make_match(goals=[
            make_goal(101, 10, 1, 0),
            make_goal(101, 10, 2, 0),
            make_goal(None, 10, 3, 0),
        ], ft1=3)
    ]

    goals_df, _, issues = extract_goal_data(matches)
    duplicate_mask = validate_goal_ids(goals_df, issues)

    assert int(duplicate_mask.sum()) == 2
    assert goals_df["goal_id"].isna().sum() == 1
    assert sum(
        issue["issue"] == "DUPLICATE_MATCH_GOAL_ID"
        for issue in issues
    ) == 2
    assert sum(
        issue["issue"] == "MISSING_GOAL_ID"
        for issue in issues
    ) == 1


def test_reconcile_matches_handles_scored_and_scoreless_matches():
    matches = [
        make_match(
            1,
            [make_goal(101, 10, 1, 0)],
            1,
            0,
        ),
        make_match(2, [], 0, 0),
    ]

    goals_df, matches_df, issues = extract_goal_data(matches)
    reconciliation = reconcile_matches(matches_df, goals_df, issues)

    first = reconciliation.set_index("match_id").loc[1]
    second = reconciliation.set_index("match_id").loc[2]

    assert bool(first["goal_count_matches_score"])
    assert bool(first["last_event_score_matches_ft"])
    assert bool(second["goal_count_matches_score"])
    assert bool(second["last_event_score_matches_ft"])


def test_reconcile_matches_detects_final_score_mismatch():
    matches = [
        make_match(
            1,
            [make_goal(101, 10, 1, 0)],
            2,
            0,
        )
    ]

    goals_df, matches_df, issues = extract_goal_data(matches)
    reconciliation = reconcile_matches(matches_df, goals_df, issues)

    row = reconciliation.iloc[0]

    assert not bool(row["goal_count_matches_score"])
    assert not bool(row["last_event_score_matches_ft"])
    assert any(
        issue["issue"] == "GOAL_COUNT_FT_SCORE_MISMATCH"
        for issue in issues
    )
    assert any(
        issue["issue"] == "LAST_GOAL_SCORE_FT_MISMATCH"
        for issue in issues
    )


def test_validate_foreign_keys_detects_invalid_references(tmp_path):
    matches = [
        make_match(
            999,
            [make_goal(101, 999, 1, 0)],
        )
    ]

    goals_df, _, issues = extract_goal_data(matches)

    pd.DataFrame({"match_id": [1]}).to_csv(
        tmp_path / "fact_match.csv", index=False
    )
    pd.DataFrame({"team_id": [10, 20]}).to_csv(
        tmp_path / "dim_team.csv", index=False
    )

    validate_foreign_keys(goals_df, issues, tmp_path)

    issue_types = {issue["issue"] for issue in issues}

    assert "INVALID_MATCH_REFERENCE" in issue_types
    assert "INVALID_SCORING_TEAM_REFERENCE" in issue_types


def test_build_summary_reports_expected_counts():
    matches = [
        make_match(
            1,
            [make_goal(101, 10, 1, 0)],
        )
    ]

    goals_df, matches_df, issues = extract_goal_data(matches)
    duplicate_mask = validate_goal_ids(goals_df, issues)
    reconciliation = reconcile_matches(matches_df, goals_df, issues)
    issues_df = pd.DataFrame(
        issues,
        columns=["match_id", "goal_id", "issue", "details"],
    )

    summary = build_summary(
        matches_df,
        goals_df,
        duplicate_mask,
        reconciliation,
        issues_df,
    )

    values = dict(zip(summary["check"], summary["count"]))

    assert values["RAW_MATCHES_PROCESSED"] == 1
    assert values["GOAL_EVENTS_EXTRACTED"] == 1
    assert values["UNIQUE_GOAL_IDS"] == 1
    assert values["MISSING_GOAL_IDS"] == 0
    assert values["DUPLICATE_GOAL_ROWS"] == 0


def test_transform_goals_creates_all_four_outputs(tmp_path):
    raw_dir = tmp_path / "raw"
    output_dir = tmp_path / "output"
    reference_dir = tmp_path / "reference"

    write_json(
        raw_dir,
        "matches.json",
        [
            make_match(
                1,
                [make_goal(101, 10, 1, 0)],
            )
        ],
    )

    reference_dir.mkdir(parents=True)
    pd.DataFrame({"match_id": [1]}).to_csv(
        reference_dir / "fact_match.csv", index=False
    )
    pd.DataFrame({"team_id": [10, 20]}).to_csv(
        reference_dir / "dim_team.csv", index=False
    )

    transform_goals(raw_dir, output_dir, reference_dir)

    expected_files = [
        "fact_goal.csv",
        "match_goal_reconciliation.csv",
        "goal_data_quality_issues.csv",
        "goal_data_quality_summary.csv",
    ]

    for filename in expected_files:
        assert (output_dir / filename).is_file()

    result = pd.read_csv(output_dir / "fact_goal.csv")

    assert len(result) == 1
    assert result.iloc[0]["goal_id"] == 101


def test_transform_goals_rejects_missing_raw_directory(tmp_path):
    with pytest.raises(NotADirectoryError):
        transform_goals(
            tmp_path / "missing",
            tmp_path / "output",
            tmp_path / "reference",
        )


def test_module_import_does_not_execute_transformation():
    project_root = Path(__file__).resolve().parents[1]

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import src.transform.transform_goals",
        ],
        cwd=project_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""


