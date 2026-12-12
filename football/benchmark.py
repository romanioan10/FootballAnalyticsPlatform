"""Measure one historical batch in its own container, including the child JVM."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

from pydantic import TypeAdapter

from .contracts import SimId
from .ingest import DATA, save_json


def resources(root):
    def value(name):
        try:
            raw = (root / name).read_text().strip()
            return int(raw) if raw.isdigit() else raw
        except OSError:
            return None
    events = value("memory.events")
    return dict(cgroup_memory_peak_bytes=value("memory.peak"),
                cgroup_memory_limit=value("memory.max"),
                cgroup_memory_events=dict(line.split() for line in events.splitlines()) if events else None,
                memory_scope="Container cgroup peak includes Python, child JVM and charged page cache; not Python RSS alone")


def run(label, runner=subprocess.run, root=Path("/sys/fs/cgroup")):
    TypeAdapter(SimId).validate_python(label)
    destination = DATA / "benchmarks" / f"{label}.json"
    if destination.exists():
        raise ValueError("Benchmark label already exists; choose a fresh label to preserve evidence")
    started = perf_counter()
    report = dict(label=label, started_at=datetime.now(timezone.utc).isoformat())
    evidence = DATA / "batch_report.json"
    previous_mtime = evidence.stat().st_mtime_ns if evidence.exists() else None
    result = runner([sys.executable, "-m", "football.batch"], check=False)
    report.update(exit_code=result.returncode, wall_seconds=round(perf_counter() - started, 3), **resources(root))
    report["status"] = "fail"
    if result.returncode == 0:
        try:
            if not evidence.exists() or evidence.stat().st_mtime_ns == previous_mtime:
                raise ValueError("Batch did not write fresh evidence; previous counts cannot validate this run")
            batch = json.loads(evidence.read_bytes())
            selection = json.loads((DATA / "selection.json").read_bytes())
            manifest = json.loads((DATA / "manifest.json").read_bytes())
            if batch["selected_match_ids"] != selection["selected"]:
                raise ValueError("Batch evidence does not match the selected source snapshot")
            report.update(status="pass", batch=batch, selected_matches=len(selection["selected"]),
                          source_bytes=sum(row["bytes"] for row in manifest),
                          events_per_wall_second=round(batch["parquet"]["events"]["rows"] / max(report["wall_seconds"], .001), 2))
        except (OSError, KeyError, ValueError, TypeError) as error:
            report.update(status="fail", error=str(error))
    save_json(destination, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True, help="Fresh evidence label, letters/numbers/underscore/hyphen only")
    args = parser.parse_args()
    try:
        report = run(args.label)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report))
    raise SystemExit(0 if report["status"] == "pass" else 1)


if __name__ == "__main__":
    main()
