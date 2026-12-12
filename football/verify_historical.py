"""Read-only verification of the active historical sample against original sources."""
import argparse
from datetime import datetime, timezone
import json
from urllib.request import urlopen

from .ingest import DATA, save_json
from .quality import review
from .store import db


def require(condition, message):
    if not condition:
        raise ValueError(message)


def player_reference(directory, selected):
    reference = {}
    for mid in selected:
        for event in json.loads((directory / f"raw/statsbomb/events/{mid}.json").read_bytes()):
            player = event.get("player") or {}
            if player.get("id") is None:
                continue
            pid, tid = player["id"], event["team"]["id"]
            row = reference.setdefault((pid, tid), dict(player_id=pid, team_id=tid, name=None,
                shots=0, pass_attempts=0, completed_passes=0))
            name = player.get("name")
            if isinstance(name, str) and (row["name"] is None or name < row["name"]):
                row["name"] = name
            kind = event["type"]["name"]
            row["shots"] += kind == "Shot"
            row["pass_attempts"] += kind == "Pass"
            row["completed_passes"] += kind == "Pass" and event["pass"].get("outcome") is None
    return reference


def compare_players(rows, reference, context):
    require(len(rows) == len(reference), f"{context}: player/team row count {len(rows)} != {len(reference)}")
    actual = {(row["player_id"], row["team_id"]): row for row in rows}
    require(len(actual) == len(rows) and actual.keys() == reference.keys(), f"{context}: duplicate/missing/wrong player keys")
    for key, expected in reference.items():
        for field, value in expected.items():
            require(actual[key].get(field) == value, f"{context} {key}: {field} disagrees with source")


def verify(directory, database, fetch):
    quality = review(directory, database)
    require(quality["status"] == "pass", f"Source/Mongo quality review failed with {quality['errors']} errors")
    overview = fetch("/api/historical/overview")
    selection = json.loads((directory / "selection.json").read_bytes())
    source_teams = quality["references"]["teams"]
    teams = fetch("/api/historical/teams?limit=500")
    require(len(teams) == len(source_teams) and len({row["team_id"] for row in teams}) == len(teams), "API team coverage/keys differ")
    for row in teams:
        expected = source_teams.get(str(row["team_id"]))
        require(expected is not None, "API returned an unknown team")
        for field, value in expected.items():
            require(row.get(field) == value, f"API team {row['team_id']} {field} disagrees with source")
        attempts = expected["pass_attempts"]
        pct = 100.0 * expected["completed_passes"] / attempts if attempts else None
        require(row["pass_completion_pct"] is None if pct is None else
                row["pass_completion_pct"] is not None and abs(row["pass_completion_pct"] - pct) < 1e-8,
                f"API team {row['team_id']} completion percentage differs")
    expected_overview = dict(metadata_matches=quality["coverage"]["metadata_matches"],
        selected_matches=len(selection["selected"]), csv_rows=quality["csv"]["rows"],
        league_goals=sum(row["goals_for"] for row in source_teams.values()),
        events=quality["counts"]["events"], shots=quality["counts"]["shots"],
        passes=quality["counts"]["pass_attempts"], completed_passes=quality["counts"]["completed_passes"])
    require(all(overview.get(k) == v for k, v in expected_overview.items()), "API overview disagrees with source")
    reference = player_reference(directory, selection["selected"])
    generation = quality["mongo"]["generation"]
    compare_players(list(database.historical_players.find({"generation": generation})), reference, "Mongo")
    for team in teams:
        tid = team["team_id"]
        expected = {key: value for key, value in reference.items() if key[1] == tid}
        require(len(expected) <= 500, "Player API cap prevents complete verification for this team")
        compare_players(fetch(f"/api/historical/players?team_id={tid}&limit=500"), expected, f"API team {tid}")
    require(fetch("/api/historical/overview") == overview, "Historical publication changed during verification; retry a settled snapshot")
    return dict(status="pass", generation=generation, selected_matches=len(selection["selected"]),
        events=quality["counts"]["events"], teams=len(teams),
        event_teams=sum(row["event_matches"] > 0 for row in source_teams.values()),
        player_team_rows=len(reference), distinct_players=len({key[0] for key in reference}),
        quality_warnings=quality["warnings"], source_csv=selection["csv"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", default="http://api:8000")
    args = parser.parse_args()
    def fetch(path):
        with urlopen(args.api_url.rstrip("/") + path, timeout=30) as response:
            return json.load(response)
    try:
        report = verify(DATA, db(), fetch)
    except Exception as error:
        report = dict(status="fail", error=str(error))
    report["checked_at"] = datetime.now(timezone.utc).isoformat()
    save_json(DATA / "historical_verification.json", report)
    print(json.dumps(report))
    raise SystemExit(0 if report["status"] == "pass" else 1)


if __name__ == "__main__":
    main()
