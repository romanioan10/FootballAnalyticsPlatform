"""Check source records independently of the Spark implementation."""
import json
from collections import Counter
from .history import api_results, event_row, read_results, reconcile
from .ingest import DATA, RAW, save_json


def inputs():
    selection = json.loads((DATA / "selection.json").read_bytes())
    fixtures = json.loads((RAW / "statsbomb/matches/11/27.json").read_bytes())
    csv = selection["csv"]
    results = read_results((RAW / csv).read_bytes())
    matches = list(reconcile(fixtures, results))
    if selection.get("api"):
        api = api_results(json.loads((RAW / selection["api"]).read_bytes()))
        for row, other in zip(matches, reconcile(fixtures, api)):
            row["api_join_status"] = other["join_status"]
    return selection, matches, len(results)


def audit():
    selection, fixtures, csv_count = inputs()
    counts = Counter()
    seen = set()
    for m in fixtures:
        mid = m["match_id"]
        if mid not in selection["selected"]:
            continue
        teams = {m["home_id"], m["away_id"]}
        lineups = json.loads((RAW / f"statsbomb/lineups/{mid}.json").read_bytes())
        if {r["team_id"] for r in lineups} != teams:
            raise ValueError(f"Lineup mismatch {mid}")
        for e in json.loads((RAW / f"statsbomb/events/{mid}.json").read_bytes()):
            eid, _, _, _, _, _, kind, outcome = event_row(e, mid, teams)
            if eid in seen:
                raise ValueError(f"Repeated event {eid}")
            seen.add(eid)
            counts[kind] += 1
            if (kind, outcome) == ("Pass", "Complete"):
                counts["completed_passes"] += 1
    sample = next(m for m in fixtures if m["match_id"] in selection["selected"])
    team = sample["home_id"]
    scores = [(m["hg"], m["ag"]) if m["home_id"] == team else (m["ag"], m["hg"])
              for m in fixtures if team in (m["home_id"], m["away_id"])]
    wins = sum(gf > ga for gf, ga in scores)
    draws = sum(gf == ga for gf, ga in scores)
    report = dict(metadata_matches=len(fixtures), csv_rows=csv_count, events=len(seen),
                  selected_matches=len(selection["selected"]), joins=dict(Counter(m["join_status"] for m in fixtures)),
                  unresolved=[m for m in fixtures if m["join_status"] != "matched"],
                  shots=counts["Shot"], passes=counts["Pass"], completed_passes=counts["completed_passes"],
                  sample=sample, source=selection["csv"],
                  sample_team=dict(team_id=team, name=sample["home"], matches_played=len(scores),
                                   wins=wins, draws=draws, losses=len(scores)-wins-draws, points=3*wins+draws))
    if selection.get("api"):
        report["api_joins"] = dict(Counter(m["api_join_status"] for m in fixtures))
        report["api_unresolved"] = [m for m in fixtures if m["api_join_status"] != "matched"]
    save_json(DATA / "validation.json", report)
    return report


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=True))
