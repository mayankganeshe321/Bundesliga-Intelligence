import json

import pytest

from src.transform import transform_matches as tm


def sample_match(match_id=100):
    return {
        "matchID": match_id,
        "leagueShortcut": "bl1",
        "leagueSeason": 2020,
        "matchDateTimeUTC": "2020-09-18T18:30:00",
        "team1": {"teamId": 40},
        "team2": {"teamId": 7},
        "group": {"groupOrderID": 1},
        "location": {"locationID": 12},
        "matchResults": [
            {
                "resultTypeID": 0,
                "resultName": "Halbzeit",
                "pointsTeam1": 1,
                "pointsTeam2": 0,
            },
            {
                "resultTypeID": 0,
                "resultName": "Endergebnis",
                "pointsTeam1": 2,
                "pointsTeam2": 1,
            },
        ],
        "matchIsFinished": True,
        "numberOfViewers": 25000,
        "lastUpdateDateTime": "2020-09-18T21:00:00",
    }


def write_json(path, data):
    path.write_text(
        json.dumps(data),
        encoding="utf-8",
    )


def test_transform_match_preserves_match_data():
    result = tm.transform_match(sample_match())

    assert result["match_id"] == 100
    assert result["home_team_id"] == 40
    assert result["away_team_id"] == 7
    assert result["home_goals_ht"] == 1
    assert result["away_goals_ht"] == 0
    assert result["home_goals_ft"] == 2
    assert result["away_goals_ft"] == 1
    assert result["venue_id"] == 12


def test_result_type_fallback():
    match = sample_match()

    match["matchResults"] = [
        {
            "resultTypeID": 1,
            "resultName": "Unknown",
            "pointsTeam1": 1,
            "pointsTeam2": 0,
        },
        {
            "resultTypeID": 2,
            "resultName": "Unknown",
            "pointsTeam1": 2,
            "pointsTeam2": 1,
        },
    ]

    result = tm.transform_match(match)

    assert result["home_goals_ht"] == 1
    assert result["home_goals_ft"] == 2


def test_missing_full_time_result_raises_error():
    match = sample_match()
    match["matchResults"] = []

    with pytest.raises(ValueError, match="Full-time result missing"):
        tm.transform_match(match)


def test_selected_file_transformation(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()

    write_json(raw_dir / "bl1_2020.json", [sample_match()])
    write_json(raw_dir / "bl2_2020.json", [sample_match(200)])

    output = tmp_path / "selected" / "fact_match.csv"

    df = tm.transform_all_matches(
        raw_dir=raw_dir,
        files=["bl1_2020.json"],
        output_path=output,
    )

    assert len(df) == 1
    assert df.iloc[0]["match_id"] == 100
    assert output.exists()


def test_selected_files_require_explicit_output(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()

    write_json(raw_dir / "bl1_2020.json", [sample_match()])

    with pytest.raises(ValueError, match="explicit output_path"):
        tm.transform_all_matches(
            raw_dir=raw_dir,
            files=["bl1_2020.json"],
        )


def test_missing_raw_file_raises_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        tm.transform_all_matches(
            raw_dir=tmp_path,
            files=["missing.json"],
            output_path=tmp_path / "output.csv",
        )


def test_import_does_not_create_processed_directory(tmp_path, monkeypatch):
    processed_dir = tmp_path / "processed"

    monkeypatch.setattr(tm, "PROCESSED_DIR", processed_dir)

    assert not processed_dir.exists()
