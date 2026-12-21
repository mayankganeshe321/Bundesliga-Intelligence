import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from src.transform import transform_teams as tt


def make_team(team_id, name=None, short=None, icon=None):
    return {
        "teamId": team_id,
        "teamName": name,
        "shortName": short,
        "teamIconUrl": icon,
    }


def make_match(team1=None, team2=None):
    return {
        "team1": team1,
        "team2": team2,
    }


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_extract_teams_preserves_team_fields(tmp_path):
    write_json(
        tmp_path / "matches.json",
        [make_match(
            make_team(40, "Bayern", "FCB", "bayern.png"),
            make_team(7, "Dortmund", "BVB", "dortmund.png"),
        )],
    )

    df = tt.extract_teams(tmp_path)

    assert list(df.columns) == [
        "team_id", "team_name", "short_name", "icon_url"
    ]
    assert len(df) == 2
    assert df.iloc[0]["team_id"] == 7
    assert df.iloc[1]["team_id"] == 40
    assert df.set_index("team_id").loc[40, "team_name"] == "Bayern"


def test_latest_non_null_metadata_is_preserved(tmp_path):
    write_json(
        tmp_path / "a.json",
        [make_match(make_team(40, "Old Name", "OLD", "old.png"))],
    )
    write_json(
        tmp_path / "b.json",
        [make_match(make_team(40, "New Name", None, "new.png"))],
    )

    df = tt.extract_teams(tmp_path)
    row = df.iloc[0]

    assert row["team_name"] == "New Name"
    assert row["short_name"] == "OLD"
    assert row["icon_url"] == "new.png"


def test_missing_team_and_team_id_are_skipped(tmp_path):
    write_json(
        tmp_path / "matches.json",
        [
            make_match(None, make_team(None, "Unknown")),
            make_match("invalid", make_team(10, "Valid")),
        ],
    )

    with pytest.raises(ValueError, match="Invalid team1 record"):
        tt.extract_teams(tmp_path)


def test_missing_team_side_is_skipped(tmp_path):
    write_json(
        tmp_path / "matches.json",
        [make_match(None, make_team(10, "Valid"))],
    )

    df = tt.extract_teams(tmp_path)

    assert len(df) == 1
    assert df.iloc[0]["team_id"] == 10


def test_duplicate_team_ids_are_deduplicated(tmp_path):
    write_json(
        tmp_path / "matches.json",
        [make_match(
            make_team(10, "Same"),
            make_team(10, "Updated"),
        )],
    )

    df = tt.extract_teams(tmp_path)

    assert len(df) == 1
    assert df.iloc[0]["team_name"] == "Updated"


def test_extract_teams_rejects_non_list_json(tmp_path):
    write_json(tmp_path / "invalid.json", {"teamId": 10})

    with pytest.raises(ValueError, match="Expected a JSON list"):
        tt.extract_teams(tmp_path)


def test_extract_teams_rejects_non_dict_records(tmp_path):
    write_json(tmp_path / "invalid.json", ["invalid"])

    with pytest.raises(ValueError, match="Invalid match record"):
        tt.extract_teams(tmp_path)


def test_extract_teams_rejects_invalid_team_record(tmp_path):
    write_json(
        tmp_path / "invalid.json",
        [make_match("invalid", None)],
    )

    with pytest.raises(ValueError, match="Invalid team1 record"):
        tt.extract_teams(tmp_path)


def test_extract_teams_rejects_missing_selected_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        tt.extract_teams(tmp_path, files=["missing.json"])


def test_extract_teams_rejects_empty_raw_directory(tmp_path):
    with pytest.raises(ValueError, match="No raw JSON files"):
        tt.extract_teams(tmp_path)


def test_selected_file_transformation(tmp_path):
    raw = tmp_path / "raw"
    write_json(
        raw / "a.json",
        [make_match(make_team(10, "Selected"))],
    )
    write_json(
        raw / "b.json",
        [make_match(make_team(20, "Not Selected"))],
    )

    output = tmp_path / "output" / "dim_team.csv"

    df = tt.transform_teams(
        raw_dir=raw,
        files=["a.json"],
        output_path=output,
    )

    assert len(df) == 1
    assert df.iloc[0]["team_id"] == 10
    assert output.is_file()


def test_selected_files_require_explicit_output(tmp_path):
    write_json(
        tmp_path / "a.json",
        [make_match(make_team(10, "Selected"))],
    )

    with pytest.raises(ValueError, match="explicit output_path"):
        tt.transform_teams(raw_dir=tmp_path, files=["a.json"])


def test_transform_teams_writes_csv(tmp_path):
    raw = tmp_path / "raw"
    write_json(
        raw / "a.json",
        [make_match(make_team(10, "Bayern", "FCB", "bayern.png"))],
    )

    output = tmp_path / "output" / "dim_team.csv"

    tt.transform_teams(raw_dir=raw, output_path=output)

    result = pd.read_csv(output)

    assert len(result) == 1
    assert result.iloc[0]["team_name"] == "Bayern"


def test_module_import_does_not_execute_transformation():
    project_root = Path(__file__).resolve().parents[1]

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import src.transform.transform_teams",
        ],
        cwd=project_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""
