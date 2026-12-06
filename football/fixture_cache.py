"""Prepare this user's private offline cache from pinned public source revisions."""
import hashlib
import json
import zipfile

from .ingest import BASE as STATS, MIRROR as RESULTS, FIX, atomic, download


def checked(content, digest):
    return hashlib.sha256(content).hexdigest() == digest


def fetch(url, digest):
    def verify(data):
        if not checked(data, digest):
            raise ValueError(f"Unexpected checksum at {url}")
    return download(url, verify)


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
