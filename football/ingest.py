"""Validate, preserve and select an explicit historical input snapshot."""
import argparse
import hashlib
from http.client import IncompleteRead
import json
import os
import time
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .history import api_results, read_results

DATA = Path(os.getenv("DATA_DIR", "data"))
RAW = DATA / "raw"
BASE = "https://raw.githubusercontent.com/hudl/open-data/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/data/"
CSV = "https://www.football-data.co.uk/mmz4281/1516/SP1.csv"
API = "https://api.football-data.org/v4/competitions/PD/matches?season=2015&status=FINISHED"
MIRROR = "https://raw.githubusercontent.com/rsibi/epl-prediction-2017/21a473fbe8c70b82c19e7ea287a5a9eb2387c56c/Data/Spain/SP1_15.csv"
FIX = Path(__file__).resolve().parents[1] / "fixtures"


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_bytes(content)
    temp.replace(path)


def save_json(path, obj):
    atomic(path, json.dumps(obj, indent=2, ensure_ascii=False).encode())


def inspect(path, content, participants=None):
    if path.startswith("football_data_org/"):
        try:
            return api_results(json.loads(content))
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Malformed historical API result") from exc
    if path.endswith(".csv"):
        rows = read_results(content)
        pairs = {(home, away) for _, home, away, _, _ in rows}
        teams = {team for pair in pairs for team in pair}
        if len(rows) != 380 or len(pairs) != 380 or len(teams) != 20:
            raise ValueError("Expected home and away SP1 fixtures for 20 teams")
        return rows
    rows = json.loads(content)
    keys = ("competition_id", "season_id") if "competitions" in path else (
        ("match_id", "home_score", "away_score") if "/matches/" in path else
        ("team_id", "lineup") if "/lineups/" in path else ("id", "team", "type", "minute"))
    if not isinstance(rows, list) or not rows or any(not all(k in r for k in keys) for r in rows):
        raise ValueError(f"Invalid source structure: {path}")
    if "/matches/" in path and any((m["competition"]["competition_id"], m["season"]["season_id"]) != (11, 27) for m in rows):
        raise ValueError("Wrong season")
    if participants is not None:
        if "/lineups/" in path:
            if len(rows) != 2 or {row["team_id"] for row in rows} != participants:
                raise ValueError(f"Lineup participants differ in {path}")
            if any(type(p.get("player_id")) is not int or p["player_id"] <= 0
                   for row in rows for p in row["lineup"]):
                raise ValueError(f"Invalid lineup player in {path}")
        elif any(event["team"]["id"] not in participants for event in rows):
            raise ValueError(f"Unexpected event team in {path}")
    return rows


def download(url, validate, headers=None, timeout=15):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers or {}), timeout=timeout) as response:
                payload = response.read()
                length = response.headers.get("Content-Length")
                if length is not None and len(payload) != int(length):
                    raise ValueError("Incomplete HTTP body")
            validate(payload)
            return payload
        except (OSError, IncompleteRead, ValueError, KeyError) as exc:
            permanent = isinstance(exc, HTTPError) and 400 <= exc.code < 500 and exc.code not in (408, 429)
            if permanent or attempt == 2:
                raise
            delay = 2 ** attempt
            if isinstance(exc, HTTPError):
                retry_after = exc.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    delay = min(30, max(delay, int(retry_after)))
            print(f"Retrying {url} in {delay}s after {type(exc).__name__}", flush=True)
            time.sleep(delay)


def ingest(limit=3, full=False, offline=False):
    if limit < 1:
        raise ValueError("Match limit must be positive")
    manifest = []
    cache_index = DATA / "cache-index.json"
    previous = json.loads(cache_index.read_bytes()) if cache_index.exists() else {}
    fixture_hashes = json.loads((FIX / "checksums.json").read_bytes())

    def obtain(path, url, headers=None, participants=None):
        def validate(payload):
            digest = fixture_hashes.get(path)
            if digest and hashlib.sha256(payload).hexdigest() != digest:
                raise ValueError(f"Pinned source checksum mismatch: {path}")
            return inspect(path, payload, participants)

        dest = RAW / path
        content = None
        origin = url
        method = "http"
        if dest.exists():
            cached = dest.read_bytes()
            expected = fixture_hashes.get(path) or previous.get(path, {}).get("sha256")
            if expected and hashlib.sha256(cached).hexdigest() == expected:
                content = cached
                origin = url if path in fixture_hashes else previous.get(path, {}).get("url", url)
                method = "raw_cache"
        if content is None and not offline:
            try:
                content = download(url, validate, headers)
            except (OSError, IncompleteRead, ValueError, KeyError) as exc:
                print(f"Source unavailable {url}: {exc}", flush=True)
        if content is None:
            method = "pinned_fixture"
            if path not in fixture_hashes:
                raise FileNotFoundError(f"No verified offline snapshot for {path}")
            if path.startswith("statsbomb/"):
                with zipfile.ZipFile(FIX / "statsbomb-quick.zip") as archive:
                    content = archive.read(path)
            else:
                content = (FIX / path).read_bytes()
            if hashlib.sha256(content).hexdigest() != fixture_hashes[path]:
                raise ValueError(f"Damaged offline snapshot: {path}")
        rows = inspect(path, content, participants)
        if method != "raw_cache" and (not dest.exists() or dest.read_bytes() != content):
            atomic(dest, content)
        manifest.append(dict(path=path, url=origin, obtained_via=method, bytes=len(content),
                             checked_at=datetime.now(timezone.utc).isoformat(),
                             sha256=hashlib.sha256(content).hexdigest(), count=len(rows)))
        previous[path] = manifest[-1]
        save_json(cache_index, previous)
        return rows

    def stats(path, participants=None):
        return obtain("statsbomb/" + path, BASE + path, participants=participants)

    comps = stats("competitions.json")
    if not any((c["competition_id"], c["season_id"]) == (11, 27) for c in comps):
        raise ValueError("Missing selected competition/season")
    matches = stats("matches/11/27.json")
    ids = [m["match_id"] for m in matches if m["match_status"] == "available"]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Invalid match selection")
    selected = ids if full else ids[:limit]
    fixtures = {m["match_id"]: m for m in matches}
    for match_id in selected:
        match = fixtures[match_id]
        participants = {match[s + "_team"][s + "_team_id"] for s in ("home", "away")}
        for folder in ("events", "lineups"):
            stats(f"{folder}/{match_id}.json", participants)
    csv_path = "football_data_co_uk/SP1.csv"
    try:
        results = obtain(csv_path, CSV)
    except FileNotFoundError:
        csv_path = "football_data_co_uk/SP1_15.csv"
        results = obtain(csv_path, MIRROR)
    snapshot = dict(metadata_matches=len(matches), available_matches=len(ids),
                    selected=selected, csv=csv_path)
    mirror_path = "football_data_co_uk/SP1_15.csv"
    mirror = FIX / mirror_path
    if csv_path != mirror_path and mirror.exists():
        reference = mirror.read_bytes()
        if hashlib.sha256(reference).hexdigest() != fixture_hashes[mirror_path]:
            raise ValueError("Invalid reference CSV checksum")
        publisher_rows, mirror_rows = Counter(results), Counter(inspect(mirror_path, reference))
        snapshot["csv_comparison"] = dict(publisher_only=list((publisher_rows - mirror_rows).elements()),
                                          mirror_only=list((mirror_rows - publisher_rows).elements()))
    token = os.environ.get("FOOTBALL_DATA_API_KEY")
    api_path = "football_data_org/PD-2015.json"
    snapshot["api_status"] = "offline" if offline else "no_token"
    if token:
        try:
            obtain(api_path, API, {"X-Auth-Token": token})
            snapshot["api"] = api_path
            snapshot["api_status"] = manifest[-1]["obtained_via"]
        except FileNotFoundError:
            snapshot["api_status"] = "offline" if offline else "unavailable"
            print("Historical API unavailable; using preserved season CSV")
    save_json(DATA / "manifest.json", manifest)
    save_json(DATA / "selection.json", snapshot)
    print(json.dumps(snapshot))
    return snapshot


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    selection = cli.add_mutually_exclusive_group()
    selection.add_argument("--limit-matches", "--limit", dest="limit", type=int, default=3)
    selection.add_argument("--full", action="store_true")
    cli.add_argument("--offline", action="store_true")
    ingest(**vars(cli.parse_args()))
