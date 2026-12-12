"""Real Mongo validation; run in Compose after Mongo is healthy, never silently skip."""
from copy import deepcopy
import os
from uuid import uuid4

import pytest
from bson.int64 import Int64
from pymongo import MongoClient
from pymongo.errors import WriteError

from football.mongo_schema import ensure_validators, inspect
from football.producer import DEFAULT, generate
from football.verify_simulation import recount


@pytest.fixture
def database():
    client = MongoClient(os.getenv("MONGO_URI", "mongodb://mongo:27017"), serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    name = "football_schema_test_" + uuid4().hex
    result = client[name]
    try:
        yield result
    finally:
        client.drop_database(name)
        client.close()


def documents():
    scope = dict(competition_id=11, season_id=27, generation="0" * 64,
                 source="isolated schema test", processed_at="2026-12-12T00:00:00Z")
    event = next(generate("schema-test", 7, 1, DEFAULT)).model_dump()
    return {
        "historical_teams": dict(scope, team_id=220, name="Real Madrid", matches_played=1,
            wins=1, draws=0, losses=0, points=3, goals_for=1, goals_against=0, goal_difference=1,
            event_matches=1, shots=1, pass_attempts=1, completed_passes=1, pass_completion_pct=100.0),
        "historical_players": dict(scope, player_id=1, team_id=220, name=None,
            shots=1, pass_attempts=1, completed_passes=1),
        "historical_team_matches": dict(scope, team_id=220, name="Real Madrid", match_id=1,
            date="2015-09-01", opponent_id=1041, opponent="Sporting", venue="home", goals_for=1,
            goals_against=0, goal_difference=1, result="W", points=3, match_number=1,
            cumulative_points=3, cumulative_goals_for=1, cumulative_goals_against=0, cumulative_goal_difference=1),
        "historical_overview": dict(scope, _id="11/27", metadata_matches=1, selected_matches=1,
            csv_rows=1, events=2, shots=1, passes=1, completed_passes=1, league_goals=1,
            team_match_rows=2, history_version=1, source_csv="isolated.csv", joins=dict(matched=1)),
        "simulation_fixtures": dict(_id=event["simulation_id"], home_team_id=event["home_team_id"],
            away_team_id=event["away_team_id"]),
        "simulation_events": event,
        "simulation_summaries": dict(recount([event], "schema-test", 1), _id="schema-test"),
        "simulation_quarantine": dict(_id="0/0", reason="Rejected malformed input", payload="{}", batch=1),
    }


def test_install_is_idempotent_and_real_writes_remain_valid(database):
    assert inspect(database)["status"] == "fail"  # Missing rules are not a successful audit.
    assert ensure_validators(database)["status"] == "pass"
    for name, row in documents().items():
        database[name].insert_one(deepcopy(row))
    before = {name: list(database[name].find()) for name in documents()}
    assert ensure_validators(database)["status"] == "pass"
    assert {name: list(database[name].find()) for name in documents()} == before
    database.historical_players.update_one({}, {"$set": {"name": "Player"}})
    assert inspect(database)["status"] == "pass"


@pytest.mark.parametrize("name,field,value", [
    ("historical_teams", "wins", -1),
    ("historical_teams", "points", 2),
    ("historical_teams", "goal_difference", 100),
    ("historical_teams", "event_matches", 0),
    ("historical_players", "completed_passes", 2),
    ("historical_players", "player_id", True),
    ("historical_team_matches", "points", 0),
    ("historical_team_matches", "opponent_id", 220),
    ("historical_team_matches", "result", "unknown"),
    ("historical_overview", "completed_passes", 2),
    ("simulation_fixtures", "away_team_id", "same"),
    ("simulation_events", "outcome", "unknown"),
    ("simulation_events", "sequence_no", 1801),
    ("simulation_events", "team_id", 999),
    ("simulation_events", "unexpected", 1),
    ("simulation_summaries", "completed_passes", 2),
    ("simulation_summaries", "events", 1801),
    ("simulation_summaries", "_id", "wrong-summary-id"),
    ("simulation_quarantine", "batch", -1),
    ("simulation_quarantine", "payload", "x" * 8001),
])
def test_database_rejects_malformed_direct_writes(database, name, field, value):
    ensure_validators(database)
    row = documents()[name]
    row[field] = value
    with pytest.raises(WriteError) as error:
        database[name].insert_one(row)
    assert error.value.code == 121
    assert database[name].count_documents({}) == 0


def test_nullable_unobserved_metrics_int64_and_invalid_updates(database):
    ensure_validators(database)
    row = documents()["historical_teams"]
    row.update(event_matches=0, shots=None, pass_attempts=None, completed_passes=None, pass_completion_pct=None)
    row["matches_played"] = Int64(1)
    database.historical_teams.insert_one(row)
    with pytest.raises(WriteError) as error:
        database.historical_teams.update_one({}, {"$unset": {"name": ""}})
    assert error.value.code == 121
    assert database.historical_teams.find_one()["name"] == "Real Madrid"
    assert inspect(database)["status"] == "pass"


@pytest.mark.parametrize("mutation", ["same_participants", "wrong_event_team", "summary_count", "summary_goals"])
def test_cross_field_rules_reject_individually_well_typed_values(database, mutation):
    ensure_validators(database)
    name = "simulation_events" if mutation in ("same_participants", "wrong_event_team") else "simulation_summaries"
    row = documents()[name]
    if mutation == "same_participants":
        row["away_team_id"] = row["home_team_id"]
    elif mutation == "wrong_event_team":
        row["team_id"] = next(t for t in (220, 221, 322) if t not in (row["home_team_id"], row["away_team_id"]))
    elif mutation == "summary_count":
        row["events"] += 1
    else:
        row["home_score"] = row["shots"] + 1
    with pytest.raises(WriteError) as error:
        database[name].insert_one(row)
    assert error.value.code == 121


def test_preflight_refuses_invalid_existing_data_without_changes(database):
    database.historical_players.insert_one({"_id": "legacy-invalid", "completed_passes": "bad type"})
    before = list(database.historical_players.find())
    with pytest.raises(ValueError, match="Existing records fail"):
        ensure_validators(database)
    assert list(database.historical_players.find()) == before
    assert database.historical_players.options().get("validator") is None
    assert "simulation_events" not in database.list_collection_names()


def test_existing_custom_validator_is_not_overwritten(database):
    rule = {"$jsonSchema": {"bsonType": "object"}}
    database.create_collection("simulation_events", validator=rule)
    with pytest.raises(ValueError, match="different validator"):
        ensure_validators(database)
    assert database.simulation_events.options()["validator"] == rule
    assert "historical_teams" not in database.list_collection_names()
