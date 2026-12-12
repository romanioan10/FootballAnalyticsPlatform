import json
from types import SimpleNamespace

from football import benchmark


def test_success_uses_container_peak_and_matching_batch_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "DATA", tmp_path)
    (tmp_path / "selection.json").write_text(json.dumps({"selected": [1, 2]}))
    (tmp_path / "manifest.json").write_text(json.dumps([{"bytes": 123}]))
    (tmp_path / "memory.peak").write_text("45678")
    (tmp_path / "memory.max").write_text("max")
    (tmp_path / "memory.events").write_text("oom 0\noom_kill 0\n")
    def execute(command, check):
        assert command[-2:] == ["-m", "football.batch"] and not check
        (tmp_path / "batch_report.json").write_text(json.dumps(
            {"selected_match_ids": [1, 2], "parquet": {"events": {"rows": 100}}}))
        return SimpleNamespace(returncode=0)
    report = benchmark.run("measured", execute, tmp_path)
    assert report["status"] == "pass" and report["cgroup_memory_peak_bytes"] == 45678
    assert report["cgroup_memory_events"]["oom_kill"] == "0"
    assert report["selected_matches"] == 2 and report["source_bytes"] == 123


def test_failed_batch_never_reuses_previous_success_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "DATA", tmp_path)
    previous = '{"selected_match_ids":[1],"parquet":{"events":{"rows":999}}}'
    (tmp_path / "batch_report.json").write_text(previous)
    report = benchmark.run("failed", lambda *a, **k: SimpleNamespace(returncode=7), tmp_path)
    assert report["status"] == "fail" and report["exit_code"] == 7
    assert "batch" not in report and report["cgroup_memory_peak_bytes"] is None
    assert (tmp_path / "batch_report.json").read_text() == previous


def test_missing_evidence_is_not_a_success(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "DATA", tmp_path)
    report = benchmark.run("missing", lambda *a, **k: SimpleNamespace(returncode=0), tmp_path)
    assert report["status"] == "fail" and "error" in report


def test_zero_exit_with_stale_evidence_is_not_a_success(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "DATA", tmp_path)
    (tmp_path / "batch_report.json").write_text(json.dumps({"selected_match_ids": [1], "parquet": {"events": {"rows": 100}}}))
    (tmp_path / "selection.json").write_text(json.dumps({"selected": [1]}))
    (tmp_path / "manifest.json").write_text("[]")
    report = benchmark.run("stale", lambda *a, **k: SimpleNamespace(returncode=0), tmp_path)
    assert report["status"] == "fail" and "fresh evidence" in report["error"]
