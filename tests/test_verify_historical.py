from copy import deepcopy
import json

import pytest

from football.verify_historical import compare_players, player_reference


def test_player_recount_counts_all_attributed_rows_and_preserves_null_names(tmp_path):
    path = tmp_path / "raw/statsbomb/events"
    path.mkdir(parents=True)
    base = dict(team={"id": 220}, player={"id": 1, "name": "Player"})
    rows = [dict(base, type={"name": "Pass"}, **{"pass": {}}),
            dict(base, type={"name": "Pass"}, **{"pass": {"outcome": {"name": "Incomplete"}}}),
            dict(base, type={"name": "Shot"}),
            dict(team={"id": 220}, player={"id": 2}, type={"name": "Foul Committed"}),
            dict(team={"id": 220}, type={"name": "Starting XI"})]
    (path / "1.json").write_text(json.dumps(rows))
    result = player_reference(tmp_path, [1])
    assert result[(1, 220)] == dict(player_id=1, team_id=220, name="Player", shots=1, pass_attempts=2, completed_passes=1)
    assert result[(2, 220)]["name"] is None and result[(2, 220)]["shots"] == 0
    assert len(result) == 2


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "wrong_counter", "wrong_team"])
def test_player_comparison_rejects_missing_duplicate_or_changed_records(mutation):
    reference = {(1, 220): dict(player_id=1, team_id=220, name=None, shots=1, pass_attempts=2, completed_passes=1)}
    rows = [deepcopy(reference[(1, 220)])]
    compare_players(rows, reference, "valid")
    if mutation == "missing":
        rows.clear()
    elif mutation == "duplicate":
        rows.append(rows[0])
    elif mutation == "wrong_counter":
        rows[0]["completed_passes"] += 1
    else:
        rows[0]["team_id"] = 1041
    with pytest.raises(ValueError):
        compare_players(rows, reference, "invalid")
