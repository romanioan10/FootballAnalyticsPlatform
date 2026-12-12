"""Official source identity, completeness, cache integrity and reconciliation guards."""
from copy import deepcopy
from datetime import datetime, timedelta
import hashlib
import io
import json
from urllib.error import HTTPError

import pytest

from football import laliga


def encode(page):
    return ('<html><script id="__NEXT_DATA__" type="application/json">'
            + json.dumps({"props": {"pageProps": page}})
            + '</script></html>').encode()


@pytest.fixture
def season():
    teams = list(laliga.TEAMS)
    rotation = list(range(20))
    pages = {}
    for week in range(1, 39):
        if week == 20:
            rotation = list(range(20))
        matches = []
        for i in range(10):
            h, a = rotation[i], rotation[-i-1]
            if week > 19:
                h, a = a, h
            date = datetime(2015, 8, 21, 20) + timedelta(weeks=week-1)
            matches.append({"id": week * 100 + i, "date": date.isoformat() + "+00:00",
                            "slug": f"temporada-2015-2016-example-{week}", "status": "FullTime",
                            "subscription": {"slug": "laliga-santander-2015"},
                            "home_team": {"id": h + 1, "slug": teams[h]},
                            "away_team": {"id": a + 1, "slug": teams[a]},
                            "home_score": 1, "away_score": 0})
        pages[week] = {"statusCode": 200, "competition": "primera-division", "season": "2015",
                       "canonical": laliga.BASE + str(week), "gameweek": {"week": week},
                       "matches": matches}
        rotation = [rotation[0], rotation[-1], *rotation[1:-1]]
    return pages


def test_complete_double_round_robin_and_local_kickoff_date(season):
    season[1]["matches"][0]["date"] = "2015-08-21T23:15:00+00:00"
    pages = {w: encode(p) for w, p in season.items()}
    rows = laliga.season_results(pages)
    assert len(rows) == 380
    assert rows[0][0] == "2015-08-22"
    assert sum(r[3] + r[4] for r in rows) == 380


@pytest.mark.parametrize("mutation", [
    lambda p: p.update(season="2026"),
    lambda p: p.update(competition="segunda-division"),
    lambda p: p.update(statusCode=404),
    lambda p: p.update(canonical=laliga.BASE + "2"),
    lambda p: p["gameweek"].update(week=2),
    lambda p: p["matches"].pop(),
    lambda p: p["matches"][0].update(status="Scheduled"),
    lambda p: p["matches"][0].update(home_score=None),
    lambda p: p["matches"][0].update(home_score=True),
    lambda p: p["matches"][0].update(away_score=-1),
    lambda p: p["matches"][0].update(date="2015-08-21T20:00:00"),
    lambda p: p["matches"][0].update(date="2026-08-21T20:00:00+00:00"),
    lambda p: p["matches"][0]["subscription"].update(slug="laliga-santander-2016"),
    lambda p: p["matches"][1].update(id=p["matches"][0]["id"]),
    lambda p: p["matches"][0]["home_team"].update(slug="new-unknown-club"),
])
def test_rejects_wrong_season_scope_scores_and_identity(season, mutation):
    page = deepcopy(season[1])
    mutation(page)
    with pytest.raises((ValueError, KeyError)):
        laliga.page_results(encode(page), 1)


@pytest.mark.parametrize("mutation", ["missing_week", "duplicate_id", "duplicate_pair", "changed_team_id"])
def test_rejects_incomplete_or_inconsistent_season(season, mutation):
    if mutation == "missing_week":
        season.pop(38)
    elif mutation == "duplicate_id":
        season[2]["matches"][0]["id"] = season[1]["matches"][0]["id"]
    elif mutation == "duplicate_pair":
        for side in ("home_team", "away_team"):
            season[2]["matches"][0][side] = deepcopy(season[1]["matches"][0][side])
    else:
        season[2]["matches"][0]["home_team"]["id"] = 9999
    with pytest.raises(ValueError):
        laliga.season_results({w: encode(p) for w, p in season.items()})


def test_resume_requires_hash_verified_cache_and_offline_never_downloads(tmp_path, season, monkeypatch):
    raw = encode(season[1])
    class Response(io.BytesIO):
        url = laliga.BASE + "1"
        headers = {"Content-Length": str(len(raw))}
    requests, sleeps = [], []
    def open_page(url, timeout):
        requests.append(url)
        return Response(raw)
    monkeypatch.setattr(laliga, "urlopen", open_page)
    monkeypatch.setattr(laliga.time, "sleep", sleeps.append)
    monkeypatch.setattr(laliga.time, "time", lambda: 100)
    laliga.save_json(tmp_path / "manifest.json", {"last_request_epoch": 90})
    assert laliga.Source(tmp_path).obtain(1) == raw
    assert sleeps == [20]
    assert laliga.Source(tmp_path, offline=True).obtain(1) == raw
    assert len(requests) == 1
    with pytest.raises(ValueError, match="Missing verified"):
        laliga.Source(tmp_path, offline=True).obtain(2)
    (tmp_path / "matchday-01.html").write_bytes(raw + b"tamper")
    with pytest.raises(ValueError, match="integrity"):
        laliga.Source(tmp_path).obtain(1)
    assert len(requests) == 1


@pytest.mark.parametrize("corruption", ["score", "duplicate_fixture"])
def test_reconciliation_failure_does_not_change_active_snapshot(tmp_path, season, corruption):
    official = laliga.Source(tmp_path / "raw/laliga/2015-16", offline=True)
    for week, page in season.items():
        raw = encode(page)
        name = f"matchday-{week:02d}.html"
        laliga.atomic(official.directory / name, raw)
        official.index.setdefault("pages", {})[name] = {
            "url": laliga.BASE + str(week), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(), "matchday": week,
        }
    laliga.save_json(official.index_path, official.index)
    reverse = {value: key for key, value in laliga.TEAMS.items()}
    from football.history import ALIASES
    sb_names = {value: key for key, value in ALIASES.items()}
    rows = laliga.season_results({w: encode(p) for w, p in season.items()})
    fixtures = [{"match_id": i + 1, "match_date": day,
                 "home_team": {"home_team_id": list(reverse).index(home) + 1, "home_team_name": sb_names[home]},
                 "away_team": {"away_team_id": list(reverse).index(away) + 1, "away_team_name": sb_names[away]},
                 "home_score": hg, "away_score": ag} for i, (day, home, away, hg, ag) in enumerate(rows)]
    laliga.save_json(tmp_path / "raw/statsbomb/matches/11/27.json", fixtures)
    laliga.save_json(tmp_path / "selection.json", {"csv": "test.csv", "selected": [1]})
    csv = "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG\n" + "\n".join(
        f"SP1,{datetime.fromisoformat(d):%d/%m/%Y},{h},{a},{hg},{ag}" for d,h,a,hg,ag in rows)
    laliga.atomic(tmp_path / "raw/test.csv", csv.encode())
    selection = (tmp_path / "selection.json").read_bytes()
    assert laliga.run(tmp_path, offline=True)["passed"]
    if corruption == "score":
        fixtures[0]["home_score"] = 9
    else:
        fixtures[1] = dict(deepcopy(fixtures[0]), match_id=fixtures[1]["match_id"])
    laliga.save_json(tmp_path / "raw/statsbomb/matches/11/27.json", fixtures)
    with pytest.raises(ValueError, match="fixture"):
        laliga.run(tmp_path, offline=True)
    report = json.loads((tmp_path / "laliga_verification.json").read_bytes())
    assert not report["passed"]
    assert len(report["fixture_conflicts"]) == (1 if corruption == "score" else 0)
    assert (tmp_path / "selection.json").read_bytes() == selection


@pytest.mark.parametrize("status, attempts", [(403, 1), (404, 1), (429, 1), (503, 3), (504, 3)])
def test_http_failures_are_bounded_and_do_not_create_verified_entries(tmp_path, monkeypatch, status, attempts):
    calls = []
    def fail(url, timeout):
        calls.append(url)
        raise HTTPError(url, status, "failure", {}, None)
    monkeypatch.setattr(laliga, "urlopen", fail)
    monkeypatch.setattr(laliga.time, "sleep", lambda seconds: None)
    with pytest.raises(HTTPError):
        laliga.Source(tmp_path).obtain(1)
    assert len(calls) == attempts
    index = json.loads((tmp_path / "manifest.json").read_bytes())
    assert not index.get("pages")
    assert not (tmp_path / "matchday-01.html").exists()
