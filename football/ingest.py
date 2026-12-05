"""Validate, preserve and select an explicit historical input snapshot."""
import argparse
import hashlib
import json
import os
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .history import api_results, read_results

DATA = Path(os.getenv("DATA_DIR", "data"))
RAW = DATA / "raw"
BASE = "https://raw.githubusercontent.com/hudl/open-data/master/data/"
CSV = "https://www.football-data.co.uk/mmz4281/1516/SP1.csv"
API = "https://api.football-data.org/v4/competitions/PD/matches?season=2015&status=FINISHED"
MIRROR = "https://raw.githubusercontent.com/rsibi/epl-prediction-2017/master/Data/Spain/SP1_15.csv"
FIX = Path(__file__).resolve().parents[1] / "fixtures"


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_bytes(content)
    temp.replace(path)


def save_json(path, obj):
    atomic(path, json.dumps(obj, indent=2, ensure_ascii=False).encode())


def inspect(path, content):
    if path.startswith("football_data_org/"):
        return api_results(json.loads(content))
    if path.endswith(".csv"):
        return read_results(content)
    rows = json.loads(content)
    keys = ("competition_id", "season_id") if "competitions" in path else (
        ("match_id", "home_score", "away_score") if "/matches/" in path else
        ("team_id", "lineup") if "/lineups/" in path else ("id", "team", "type", "minute"))
    if not isinstance(rows, list) or not rows or any(not all(k in r for k in keys) for r in rows):
        raise ValueError(f"Invalid source structure: {path}")
    if "/matches/" in path and any((m["competition"]["competition_id"], m["season"]["season_id"]) != (11, 27) for m in rows):
        raise ValueError("Wrong season")
    return rows


def ingest(limit=3, full=False, offline=False):
    manifest = []
    cache_index = DATA / "cache-index.json"
    previous = json.loads(cache_index.read_bytes()) if cache_index.exists() else {}
    fixture_hashes = json.loads((FIX / "checksums.json").read_bytes())

    def obtain(path, url, headers=None):
        dest = RAW / path
        content = None
        origin = url
        if dest.exists():
            cached = dest.read_bytes()
            expected = previous.get(path, {}).get("sha256") or fixture_hashes.get(path)
            if expected and hashlib.sha256(cached).hexdigest() == expected:
                content = cached
                origin = previous.get(path, {}).get("url", url)
        if content is None and not offline:
            for attempt in range(3):
                try:
                    time.sleep(0.25)
                    with urlopen(Request(url, headers=headers or {}), timeout=25) as response:
                        payload = response.read()
                        if response.headers.get("Content-Length") and len(payload) != int(response.headers["Content-Length"]):
                            raise ValueError("Incomplete HTTP body")
                    inspect(path, payload)
                    content = payload
                    break
                except (OSError, ValueError, KeyError) as exc:
                    print(f"{url} attempt {attempt + 1}: {exc}", flush=True)
                    if isinstance(exc, HTTPError) and exc.code in (401, 403, 404):
                        break
                    time.sleep(2 ** attempt)
        if content is None:
            if path not in fixture_hashes:
                raise FileNotFoundError(f"No verified offline snapshot for {path}")
            if path.startswith("statsbomb/"):
                with zipfile.ZipFile(FIX / "statsbomb-quick.zip") as archive:
                    content = archive.read(path)
            else:
                content = (FIX / path).read_bytes()
            if hashlib.sha256(content).hexdigest() != fixture_hashes[path]:
                raise ValueError(f"Damaged offline snapshot: {path}")
        rows = inspect(path, content)
        if not dest.exists() or dest.read_bytes() != content:
            atomic(dest, content)
        manifest.append(dict(path=path, url=origin, checked_at=datetime.now(timezone.utc).isoformat(),
                             sha256=hashlib.sha256(content).hexdigest(), count=len(rows)))
        previous[path] = manifest[-1]
        save_json(cache_index, previous)
        return rows

    def stats(path):
        return obtain("statsbomb/" + path, BASE + path)

    comps = stats("competitions.json")
    if not any((c["competition_id"], c["season_id"]) == (11, 27) for c in comps):
        raise ValueError("Missing selected competition/season")
    matches = stats("matches/11/27.json")
    ids = [m["match_id"] for m in matches if m["match_status"] == "available"]
    if len(set(ids)) != len(ids) or limit < 1:
        raise ValueError("Invalid match selection")
    selected = ids if full else ids[:limit]
    for match_id in selected:
        for folder in ("events", "lineups"):
            stats(f"{folder}/{match_id}.json")
    csv_path = "football_data_co_uk/SP1.csv"
    try:
        obtain(csv_path, CSV)
    except FileNotFoundError:
        csv_path = "football_data_co_uk/SP1_15.csv"
        obtain(csv_path, MIRROR)
    snapshot = dict(metadata_matches=len(matches), available_matches=len(ids),
                    selected=selected, csv=csv_path)
    token = os.environ.get("FOOTBALL_DATA_API_KEY")
    api_path = "football_data_org/PD-2015.json"
    if token:
        try:
            obtain(api_path, API, {"X-Auth-Token": token})
            snapshot["api"] = api_path
        except FileNotFoundError:
            print("Historical API unavailable; using preserved season CSV")
    save_json(DATA / "manifest.json", manifest)
    save_json(DATA / "selection.json", snapshot)
    print(json.dumps(snapshot))
    return snapshot


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--limit", type=int, default=3)
    cli.add_argument("--full", action="store_true")
    cli.add_argument("--offline", action="store_true")
    ingest(**vars(cli.parse_args()))
