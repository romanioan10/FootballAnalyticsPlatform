"""Install or audit MongoDB rules without rewriting existing records."""
import argparse
import json
from typing import get_args

from pymongo.errors import CollectionInvalid, PyMongoError

from .contracts import OUTCOMES, TeamId
from .store import db

HISTORICAL = ("historical_teams", "historical_players", "historical_team_matches", "historical_overview")
STREAMING = ("simulation_fixtures", "simulation_events", "simulation_summaries", "simulation_quarantine")


def integer(minimum=0, maximum=None, nullable=False):
    rule = dict(bsonType=["int", "long", *(["null"] if nullable else [])], minimum=minimum)
    if maximum is not None:
        rule["maximum"] = maximum
    return rule


def text(pattern=None):
    return dict(bsonType="string", minLength=1, **({"pattern": pattern} if pattern else {}))


def number(field):
    # Invalid types must fail the schema, not throw while auditing legacy records.
    return {"$convert": dict(input="$" + field, to="long", onError=None, onNull=None)}


def equal_math(field, operator, *fields):
    return {"$eq": ["$" + field, {operator: [number(f) if isinstance(f, str) else f for f in fields]}]}


def validator(properties, expressions=(), optional=(), extra=False):
    schema = dict(bsonType="object", required=[k for k in properties if k not in optional],
                  properties=dict(_id={}, **properties), additionalProperties=extra)
    rules = [{"$jsonSchema": schema}]
    if expressions:
        rules.append({"$expr": {"$and": list(expressions)}})
    return {"$and": rules}


def rules():
    tid = dict(bsonType=["int", "long"], enum=list(get_args(TeamId)))
    sid = text(r"^[a-zA-Z0-9_-]{1,64}$")
    signed = dict(bsonType=["int", "long"])
    scope = dict(competition_id=dict(bsonType=["int", "long"], enum=[11]),
                 season_id=dict(bsonType=["int", "long"], enum=[27]),
                 generation=text(r"^[0-9a-f]{64}$"), source=text(),
                 processed_at=text(r"^\d{4}-\d{2}-\d{2}T.+(Z|[+-]\d{2}:\d{2})$"))
    counts = {key: integer() for key in ("shots", "pass_attempts", "completed_passes")}
    passes = {"$lte": ["$completed_passes", "$pass_attempts"]}
    participants = dict(home_team_id=tid, away_team_id=tid)
    distinct = {"$ne": ["$home_team_id", "$away_team_id"]}
    result = {
        "historical_teams": validator(dict(scope, team_id=tid, name=text(), matches_played=integer(0, 38),
            **{k: integer() for k in ("wins", "draws", "losses", "goals_for", "goals_against", "points")},
            goal_difference=signed, event_matches=integer(0, 38),
            **{k: integer(nullable=True) for k in counts},
            pass_completion_pct=dict(bsonType=["double", "int", "long", "null"], minimum=0, maximum=100)), [
                equal_math("matches_played", "$add", "wins", "draws", "losses"),
                {"$eq": ["$points", {"$add": [{"$multiply": [3, number("wins")]}, number("draws")]}]},
                equal_math("goal_difference", "$subtract", "goals_for", "goals_against"), passes,
                {"$lte": ["$event_matches", "$matches_played"]},
                {"$cond": [{"$eq": ["$event_matches", 0]},
                    {"$and": [{"$eq": ["$" + k, None]} for k in (*counts, "pass_completion_pct")]},
                    {"$and": [{"$ne": ["$" + k, None]} for k in counts]}]},
            ]),
        "historical_players": validator(dict(scope, player_id=integer(1), team_id=tid,
            name=dict(bsonType=["string", "null"]), **counts), [passes]),
        "historical_team_matches": validator(dict(scope, team_id=tid, name=text(), match_id=integer(1),
            date=text(r"^\d{4}-\d{2}-\d{2}$"), opponent_id=tid, opponent=text(),
            venue=dict(bsonType="string", enum=["home", "away"]), goals_for=integer(), goals_against=integer(),
            goal_difference=signed, result=dict(bsonType="string", enum=["W", "D", "L"]),
            points=integer(0, 3), match_number=integer(1, 38), cumulative_points=integer(0, 114),
            cumulative_goals_for=integer(), cumulative_goals_against=integer(), cumulative_goal_difference=signed), [
                {"$ne": ["$team_id", "$opponent_id"]},
                equal_math("goal_difference", "$subtract", "goals_for", "goals_against"),
                equal_math("cumulative_goal_difference", "$subtract", "cumulative_goals_for", "cumulative_goals_against"),
                {"$or": [{"$and": [{"$eq": ["$result", code]}, {"$eq": ["$points", points]},
                    {comparison: ["$goals_for", "$goals_against"]}]} for code, points, comparison in
                    (("W", 3, "$gt"), ("D", 1, "$eq"), ("L", 0, "$lt"))]},
            ]),
        "historical_overview": validator(dict(scope,
            **{k: integer() for k in ("metadata_matches", "selected_matches", "csv_rows", "events", "shots",
                                     "passes", "completed_passes", "league_goals", "team_match_rows")},
            history_version=integer(1), source_csv=text(),
            joins=dict(bsonType="object", required=["matched"], properties=dict(matched=integer()))), [
                {"$eq": ["$_id", "11/27"]}, {"$lte": ["$selected_matches", "$metadata_matches"]},
                {"$lte": ["$completed_passes", "$passes"]}, {"$lte": ["$shots", "$events"]},
                {"$lte": ["$passes", "$events"]},
            ], extra=True),
        "simulation_fixtures": validator(participants, [distinct], extra=False),
        "simulation_events": validator(dict(participants, simulation_id=sid,
            schema_version=dict(bsonType=["int", "long"], enum=[1]),
            competition=dict(bsonType="string", enum=["la_liga"]),
            season=dict(bsonType="string", enum=["2015_2016"]),
            sequence_no=integer(1, 1800), event_id=text(r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$"),
            match_clock_minute=integer(0, 90), player_id=integer(1, nullable=True),
            event_type=dict(bsonType="string", enum=list(OUTCOMES)), outcome=text(),
            event_timestamp=text(r"^\d{4}-\d{2}-\d{2}T.+(Z|[+-]\d{2}:\d{2})$"),
            calibration_source=text(), team_id=tid), [distinct,
                {"$in": ["$team_id", ["$home_team_id", "$away_team_id"]]},
                {"$or": [{"$and": [{"$eq": ["$event_type", kind]}, {"$in": ["$outcome", outcomes]}]}
                         for kind, outcomes in OUTCOMES.items()]},
            ], optional=("player_id",)),
        "simulation_summaries": validator(dict(participants, simulation_id=sid, minute=integer(0, 90),
            **{k: integer() for k in ("home_score", "away_score", "shots", "pass_attempts", "completed_passes", "fouls")},
            events=integer(1, 1800)), [distinct, passes, {"$eq": ["$_id", "$simulation_id"]},
                equal_math("events", "$add", "shots", "pass_attempts", "fouls"),
                {"$lte": [{"$add": [number("home_score"), number("away_score")]}, "$shots"]},
            ]),
        "simulation_quarantine": validator(dict(reason=dict(bsonType="string", minLength=1, maxLength=1500),
            payload=dict(bsonType="string", maxLength=8000), batch=integer())),
    }
    result["simulation_fixtures"]["$and"][0]["$jsonSchema"]["properties"]["_id"] = sid
    return result


def inspect(database, names=None):
    selected = rules()
    names = tuple(names or selected)
    options = {c["name"]: c.get("options", {}) for c in database.list_collections()}
    records = {}
    for name in names:
        rule = selected[name]
        collection = database[name]
        invalid = {"$nor": [rule]}
        settings = options.get(name, {})
        records[name] = dict(documents=collection.count_documents({}), invalid=collection.count_documents(invalid),
            examples=[str(row["_id"]) for row in collection.find(invalid, {"_id": 1}).limit(5)],
            configured=settings.get("validator") == rule and settings.get("validationLevel", "strict") == "strict"
                       and settings.get("validationAction", "error") == "error")
    return dict(status="pass" if all(r["configured"] and not r["invalid"] for r in records.values()) else "fail",
                collections=records)


def ensure_validators(database, names=None):
    selected = rules()
    names = tuple(names or selected)
    before = inspect(database, names)
    if any(row["invalid"] for row in before["collections"].values()):
        raise ValueError("Existing records fail validation; nothing rewritten: " + json.dumps(before))
    options = {c["name"]: c.get("options", {}) for c in database.list_collections()}
    for name in names:
        current = options.get(name, {}).get("validator")
        if current and current != selected[name]:
            raise ValueError(f"{name} already has a different validator; review it before changing rules")
    for name in names:
        if before["collections"][name]["configured"]:
            continue
        settings = dict(validator=selected[name], validationLevel="strict", validationAction="error")
        if name not in options:
            try:
                database.create_collection(name, **settings)
                continue
            except CollectionInvalid:
                # Another initializer may have created it. Never overwrite unknown rules.
                current = database[name].options().get("validator")
                if current and current != selected[name]:
                    raise ValueError(f"{name} was created with different rules")
        database.command("collMod", name, **settings)
    after = inspect(database, names)
    if after["status"] != "pass":
        raise ValueError("Post-install validation failed: " + json.dumps(after))
    return after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Preflight existing records and install strict/error rules")
    args = parser.parse_args()
    try:
        report = ensure_validators(db()) if args.apply else inspect(db())
    except (ValueError, PyMongoError) as error:
        report = dict(status="fail", error=str(error))
    print(json.dumps(report))
    raise SystemExit(0 if report["status"] == "pass" else 1)


if __name__ == "__main__":
    main()
