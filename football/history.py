"""Source-specific validation and exact fixture reconciliation."""
import csv
import io
from collections import defaultdict
from datetime import datetime

# StatsBomb to Football-Data, scoped to SP1 2015/16.
ALIASES = {
    "Athletic Club": "Ath Bilbao", "Atlético Madrid": "Ath Madrid",
    "Celta Vigo": "Celta", "Espanyol": "Espanol", "Levante UD": "Levante",
    "Málaga": "Malaga", "Rayo Vallecano": "Vallecano",
    "RC Deportivo La Coruña": "La Coruna", "Real Betis": "Betis",
    "Real Sociedad": "Sociedad", "Sporting Gijón": "Sp Gijon",
    **{n: n for n in ("Barcelona", "Eibar", "Getafe", "Granada", "Las Palmas",
                       "Real Madrid", "Sevilla", "Valencia", "Villarreal")},
}


def read_results(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("cp1252")))
    fields = {
        "Div", "Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"}
    if not fields.issubset(reader.fieldnames or []):
        raise ValueError("Unexpected results CSV header")
    rows = []
    for row in reader:
        if not any(row.values()):
            continue
        if any(not row.get(field) for field in fields):
            raise ValueError(f"Incomplete results CSV at line {reader.line_num}")
        if row["Div"] != "SP1":
            raise ValueError("Unexpected division")
        fmt = "%d/%m/%Y" if len(row["Date"].split("/")[-1]) == 4 else "%d/%m/%y"
        day = datetime.strptime(row["Date"], fmt)
        home, away = row["HomeTeam"], row["AwayTeam"]
        hg, ag = int(row["FTHG"]), int(row["FTAG"])
        if not home or not away or home == away or min(hg, ag) < 0 or not "2015-08" <= day.date().isoformat() < "2016-06":
            raise ValueError("Invalid 2015/16 result")
        rows.append((day.date().isoformat(), home, away, hg, ag))
    if not rows:
        raise ValueError("Empty results CSV")
    return rows


def api_results(payload):
    """Normalize documented v4 finished results. Preserve unknown names for the join report."""
    api_names = {
        **ALIASES, "Barça": "Barcelona", "Club Atlético de Madrid": "Ath Madrid",
        "Real Madrid CF": "Real Madrid", "FC Barcelona": "Barcelona",
        "RCD Espanyol de Barcelona": "Espanol", "Real Sporting de Gijón": "Sp Gijon",
        "RC Deportivo de La Coruña": "La Coruna", "RC Celta de Vigo": "Celta",
        "Real Betis Balompié": "Betis", "Real Sociedad de Fútbol": "Sociedad",
        "Rayo Vallecano de Madrid": "Vallecano", "Málaga CF": "Malaga",
        "Athletic Club Bilbao": "Ath Bilbao", "Sevilla FC": "Sevilla", "Valencia CF": "Valencia",
        "Granada CF": "Granada", "UD Las Palmas": "Las Palmas", "SD Eibar": "Eibar",
        "Getafe CF": "Getafe", "Villarreal CF": "Villarreal",
    }
    results = []
    for match in payload["matches"]:
        if (match["competition"]["code"] != "PD" or match["status"] != "FINISHED"
                or not match["season"]["startDate"].startswith("2015-")):
            raise ValueError("Unexpected competition, status or season in API response")
        sides = []
        for side in ("homeTeam", "awayTeam"):
            team = match[side]
            sides.append(api_names.get(team["name"], api_names.get(team.get("shortName"), team["name"])))
        score = match["score"]["fullTime"]
        if any(type(score[k]) is not int or score[k] < 0 for k in ("home", "away")):
            raise ValueError("Incomplete API score")
        results.append((match["utcDate"][:10], *sides, score["home"], score["away"]))
    if not results:
        raise ValueError("No accessible 2015/16 results")
    return results


def reconcile(matches, rows):
    index = defaultdict(list)
    for date, home, away, hg, ag in rows:
        index[date, home, away].append((hg, ag))
    for m in matches:
        home, away = [m[s + "_team"][s + "_team_name"] for s in ("home", "away")]
        candidates = index[m["match_date"], ALIASES.get(home), ALIASES.get(away)]
        score = (m["home_score"], m["away_score"])
        status = "missing"
        if len(candidates) > 1:
            status = "ambiguous"
        elif candidates:
            status = "matched" if candidates[0] == score else "score_conflict"
        yield dict(match_id=m["match_id"], date=m["match_date"], home=home, away=away,
                   home_id=m["home_team"]["home_team_id"], away_id=m["away_team"]["away_team_id"],
                   hg=score[0], ag=score[1], join_status=status,
                   unmapped_teams=[name for name in (home, away) if name not in ALIASES],
                   csv_hg=candidates[0][0] if len(candidates) == 1 else None,
                   csv_ag=candidates[0][1] if len(candidates) == 1 else None)


def event_row(event, match_id, participants):
    team = event["team"]["id"]
    kind = event["type"]["name"]
    if team not in participants or not event["id"] or event["minute"] < 0:
        raise ValueError(f"Bad event in {match_id}")
    player = event.get("player") or {}
    outcome = None
    if kind == "Pass":
        payload = event.get("pass")
        if not isinstance(payload, dict):
            raise ValueError(f"Missing pass object for event {event['id']} in {match_id}")
        details = payload.get("outcome")
        if details is not None:
            if not isinstance(details, dict) or not details.get("name"):
                raise ValueError(f"Invalid pass outcome for event {event['id']} in {match_id}")
            outcome = details["name"]
    elif kind == "Shot":
        outcome = event["shot"]["outcome"]["name"]
    return (event["id"], match_id, event["minute"], team, player.get("id"),
            player.get("name"), kind, outcome)
