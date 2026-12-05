"""Prepare this user's private offline cache from pinned public source revisions."""
import hashlib
import json
import time
import zipfile
from urllib.request import urlopen

from .ingest import FIX, atomic

STATS = "https://raw.githubusercontent.com/hudl/open-data/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/data/"
RESULTS = "https://raw.githubusercontent.com/rsibi/epl-prediction-2017/21a473fbe8c70b82c19e7ea287a5a9eb2387c56c/Data/Spain/SP1_15.csv"


def checked(content, digest):
    return hashlib.sha256(content).hexdigest() == digest


def fetch(url, digest):
    for attempt in range(3):
        try:
            time.sleep(.25)
            with urlopen(url, timeout=30) as response:
                data = response.read()
            if not checked(data, digest):
                raise ValueError(f"Unexpected checksum at {url}")
            return data
        except (ValueError, OSError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def prepare():
    checks = json.loads((FIX / "checksums.json").read_bytes())
    archive = FIX / "statsbomb-quick.zip"
    members = {k: v for k, v in checks.items() if k.startswith("statsbomb/")}
    valid = False
    if archive.exists():
        try:
            with zipfile.ZipFile(archive) as source:
                valid = all(checked(source.read(k), v) for k, v in members.items())
        except (zipfile.BadZipFile, KeyError):
            pass
    if not valid:
        temp = archive.with_suffix(".part")
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as target:
            for path, digest in members.items():
                target.writestr(path, fetch(STATS + path.removeprefix("statsbomb/"), digest))
        temp.replace(archive)
    name = "football_data_co_uk/SP1_15.csv"
    csv = FIX / name
    if not csv.exists() or not checked(csv.read_bytes(), checks[name]):
        atomic(csv, fetch(RESULTS, checks[name]))
    print(f"Verified {len(checks)} private offline source files.")


if __name__ == "__main__":
    prepare()
