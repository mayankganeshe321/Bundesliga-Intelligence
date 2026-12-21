import json

from src.quality.validate_raw import validate_file, validate_raw_files


def valid_match(match_id=1):
    return {
        "matchID": match_id,
        "matchDateTimeUTC": "2020-01-01T15:30:00",
        "leagueShortcut": "bl1",
        "leagueSeason": 2020,
        "team1": {"teamId": 1},
        "team2": {"teamId": 2},
        "matchResults": [
            {"resultTypeID": 2, "resultName": "Endergebnis"}
        ],
        "matchIsFinished": True,
    }


def write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def test_valid_file_passes(tmp_path):
    path = tmp_path / "valid.json"
    write_json(path, [valid_match()])

    result = validate_file(path, expected_matches=1)

    assert result["status"] == "PASS"


def test_missing_required_field_fails(tmp_path):
    match = valid_match()
    del match["team1"]

    path = tmp_path / "missing.json"
    write_json(path, [match])

    result = validate_file(path, expected_matches=1)

    assert result["status"] == "FAIL"
    assert result["missing_fields"]


def test_duplicate_match_ids_fail(tmp_path):
    path = tmp_path / "duplicates.json"
    write_json(path, [valid_match(1), valid_match(1)])

    result = validate_file(path, expected_matches=2)

    assert result["status"] == "FAIL"
    assert result["duplicate_ids"] == 1


def test_finished_match_without_ft_result_fails(tmp_path):
    match = valid_match()
    match["matchResults"] = []

    path = tmp_path / "no_ft.json"
    write_json(path, [match])

    result = validate_file(path, expected_matches=1)

    assert result["status"] == "FAIL"
    assert result["missing_ft_results"] == [1]


def test_invalid_json_returns_error(tmp_path):
    path = tmp_path / "corrupt.json"
    path.write_text("{invalid json", encoding="utf-8")

    result = validate_file(path)

    assert result["status"] == "ERROR"


def test_incomplete_season_can_pass(tmp_path):
    path = tmp_path / "incomplete.json"
    write_json(path, [valid_match(), {
        **valid_match(2),
        "matchIsFinished": False,
    }])

    result = validate_file(
        path,
        expected_matches=None,
        require_all_finished=False,
    )

    assert result["status"] == "PASS"
    assert result["total_matches"] == 2
    assert result["finished_matches"] == 1


def test_selected_files_only(tmp_path):
    write_json(tmp_path / "selected.json", [valid_match()])
    write_json(tmp_path / "ignored.json", [valid_match(2)])

    results = validate_raw_files(
        raw_dir=tmp_path,
        files=["selected.json"],
        expected_matches=1,
    )

    assert len(results) == 1
    assert results[0]["file"] == "selected.json"
