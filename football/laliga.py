"""Preserve and reconcile official 2015/16 results; never synthesize event data."""
import argparse
import hashlib
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from .history import ALIASES, read_results, reconcile
from .ingest import DATA, save_json, atomic

BASE = "https://www.laliga.com/laliga-easports/resultados/2015-16/jornada-"
# Explicit season-scoped identities; LaLiga IDs are not StatsBomb IDs.
TEAMS = {
    "athletic-club": "Ath Bilbao", "atletico-de-madrid": "Ath Madrid",
    "fc-barcelona": "Barcelona", "rc-celta": "Celta", "rc-deportivo": "La Coruna",
    "sd-eibar": "Eibar", "rcd-espanyol": "Espanol", "getafe-cf": "Getafe",
    "granada-cf": "Granada", "ud-las-palmas": "Las Palmas", "levante-ud": "Levante",
    "malaga-cf": "Malaga", "rayo-vallecano": "Vallecano", "real-betis": "Betis",
    "real-madrid": "Real Madrid", "real-sociedad": "Sociedad",
    "real-sporting": "Sp Gijon", "sevilla-fc": "Sevilla", "valencia-cf": "Valencia",
    "villarreal-cf": "Villarreal",
}


class NextData(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.active = False
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("id") == "__NEXT_DATA__":
            self.scripts.append("")
            self.active = True

    def handle_data(self, data):
        if self.active:
            self.scripts[-1] += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False


def page_results(raw, week):
    """Validate the requested historical page, not a redirected current season."""
    parser = NextData()
    parser.feed(raw.decode("utf-8-sig"))
    if len(parser.scripts) != 1:
        raise ValueError("Expected one public Next.js page payload")
    page = json.loads(parser.scripts[0])["props"]["pageProps"]
    if (page.get("statusCode") != 200 or page.get("season") != "2015"
            or page.get("competition") != "primera-division"
            or page.get("gameweek", {}).get("week") != week
            or page.get("canonical") != BASE + str(week)):
        raise ValueError("Unexpected official competition, season, matchday or canonical URL")
    matches = page.get("matches")
    if not isinstance(matches, list) or len(matches) != 10:
        raise ValueError("Expected ten completed fixtures per matchday")
    rows = []
    seen = set()
    for match in matches:
        mid = match["id"]
        if type(mid) is not int or mid <= 0 or mid in seen:
            raise ValueError("Invalid or duplicate official match ID")
        seen.add(mid)
        if (match.get("status") != "FullTime"
                or match.get("subscription", {}).get("slug") != "laliga-santander-2015"
                or not match["slug"].startswith("temporada-2015-2016-")
                or not match["slug"].endswith("-" + str(week))):
            raise ValueError("Expected completed 2015/16 official match")
        home, away = (TEAMS[match[side + "_team"]["slug"]] for side in ("home", "away"))
        hg, ag = match["home_score"], match["away_score"]
        date = datetime.fromisoformat(match["date"])
        if date.tzinfo is None:
            raise ValueError("Official kickoff must include timezone")
        day = date.astimezone(ZoneInfo("Europe/Madrid")).date().isoformat()
        if (home == away or any(type(g) is not int or g < 0 for g in (hg, ag))
                or not "2015-08" <= day < "2016-06"):
            raise ValueError("Invalid official result")
        rows.append((day, home, away, hg, ag))
    if len({team for row in rows for team in row[1:3]}) != 20:
        raise ValueError("Every official matchday must contain all 20 teams once")
    return matches, rows


def season_results(pages):
    if set(pages) != set(range(1, 39)):
        raise ValueError("All 38 official matchdays are required")
    ids, rows, identities = [], [], {}
    for week in range(1, 39):
        matches, results = page_results(pages[week], week)
        ids.extend(m["id"] for m in matches)
        rows.extend(results)
        for m in matches:
            for side in ("home", "away"):
                team = m[side + "_team"]
                if type(team["id"]) is not int or team["id"] <= 0:
                    raise ValueError("Invalid official team ID")
                previous = identities.setdefault(team["slug"], team["id"])
                if previous != team["id"]:
                    raise ValueError("Official team ID changed within the season")
    pairs = Counter((r[1], r[2]) for r in rows)
    appearances = Counter(team for r in rows for team in r[1:3])
    if (len(set(ids)) != 380 or len(pairs) != 380 or set(appearances) != set(TEAMS.values())
            or set(appearances.values()) != {38} or len(set(identities.values())) != 20):
        raise ValueError("Official season is not 380 unique home/away fixtures for 20 teams")
    return rows


class Source:
    """Resume only hash-verified pages, with at least 30 s between public requests."""
    def __init__(self, directory, offline=False):
        self.directory = Path(directory)
        self.offline = offline
        self.index_path = self.directory / "manifest.json"
        self.index = json.loads(self.index_path.read_bytes()) if self.index_path.exists() else {}
        self.last_request = self.index.get("last_request_epoch", 0)

    def obtain(self, week):
        name, url = f"matchday-{week:02d}.html", BASE + str(week)
        path = self.directory / name
        entry = self.index.get("pages", {}).get(name)
        if path.exists() and entry:
            raw = path.read_bytes()
            if (entry.get("url") != url or entry.get("bytes") != len(raw)
                    or entry.get("sha256") != hashlib.sha256(raw).hexdigest()):
                raise ValueError(f"Official cache integrity failed: {name}")
            page_results(raw, week)
            return raw
        if self.offline:
            raise ValueError(f"Missing verified official cache: {name}")
        # Retry transient transport/server failures only, never access barriers.
        for attempt in range(3):
            time.sleep(max(0, 30 - (time.time() - self.last_request)))
            self.last_request = time.time()
            self.index["last_request_epoch"] = self.last_request
            save_json(self.index_path, self.index)
            try:
                with urlopen(url, timeout=60) as response:
                    final = urlparse(response.url)
                    if final.scheme != "https" or final.netloc != "www.laliga.com" or response.url != url:
                        raise ValueError("Unexpected official results redirect")
                    raw = response.read()
                    length = response.headers.get("Content-Length")
                    if length is not None and int(length) != len(raw):
                        raise ValueError("Incomplete official page")
                break
            except HTTPError as exc:
                if exc.code not in (502, 503, 504) or attempt == 2:
                    raise
                print(f"Official matchday {week}: HTTP {exc.code}; retrying after crawl delay", flush=True)
            except (URLError, socket.timeout):
                if attempt == 2:
                    raise
                print(f"Official matchday {week}: transport timeout; retrying after crawl delay", flush=True)
        page_results(raw, week)
        atomic(path, raw)
        self.index.setdefault("pages", {})[name] = {
            "url": url, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
            "fetched_at": datetime.now(timezone.utc).isoformat(), "matchday": week,
        }
        save_json(self.index_path, self.index)
        return raw


def run(directory=DATA, offline=False):
    directory = Path(directory)
    source = Source(directory / "raw/laliga/2015-16", offline)
    pages = {}
    for week in range(1, 39):
        pages[week] = source.obtain(week)
        print(f"Official LaLiga matchday {week}/38 validated", flush=True)
    rows = season_results(pages)
    fixtures_path = directory / "raw/statsbomb/matches/11/27.json"
    fixtures = json.loads(fixtures_path.read_bytes())
    joins = list(reconcile(fixtures, rows))
    selection = json.loads((directory / "selection.json").read_bytes())
    csv_rows = read_results((directory / "raw" / selection["csv"]).read_bytes())
    official_only = sorted(set(rows) - set(csv_rows))
    csv_only = sorted(set(csv_rows) - set(rows))
    errors = []
    if len(fixtures) != 380 or len({m["match_id"] for m in fixtures}) != 380:
        errors.append("Existing fixture metadata is not 380 unique matches")
    if any(row["join_status"] != "matched" for row in joins):
        errors.append("Official results disagree with fixture metadata")
    fixture_rows = [(r["date"], ALIASES.get(r["home"]), ALIASES.get(r["away"]), r["hg"], r["ag"])
                    for r in joins]
    if Counter(fixture_rows) != Counter(rows):
        errors.append("Official and existing fixture coverage differ")
    if official_only or csv_only or len(csv_rows) != 380:
        errors.append("Official results disagree with existing results CSV")
    report = {
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "source": "LaLiga official public results pages", "season": "2015/16",
        "scope": "fixture results only; no event or lineup data acquired",
        "official_matches": len(rows), "official_teams": len(TEAMS),
        "goals": sum(r[3] + r[4] for r in rows),
        "fixture_joins": dict(Counter(r["join_status"] for r in joins)),
        "official_only": official_only, "csv_only": csv_only,
        "fixture_conflicts": [r for r in joins if r["join_status"] != "matched"],
        "errors": errors, "passed": not errors,
        "inputs": {"fixtures_sha256": hashlib.sha256(fixtures_path.read_bytes()).hexdigest(),
                   "csv_path": selection["csv"],
                   "csv_sha256": hashlib.sha256((directory / "raw" / selection["csv"]).read_bytes()).hexdigest()},
        "pages": source.index["pages"],
    }
    save_json(directory / "laliga_verification.json", report)
    if errors:
        raise ValueError("; ".join(errors))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Require all 38 hash-verified cached pages")
    args = parser.parse_args()
    report = run(offline=args.offline)
    print(json.dumps({k: report[k] for k in ("passed", "official_matches", "goals", "fixture_joins")}))


if __name__ == "__main__":
    main()
