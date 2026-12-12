from copy import deepcopy

import pytest

from football.producer import DEFAULT, generate
from football.verify_simulation import compare_stores, read_events, recount


@pytest.fixture
def records():
    return [event.model_dump() for event in generate("acceptance-unit", 7, 40, DEFAULT)]


def test_recount_and_store_payload_agreement(records):
    summary = recount(records, "acceptance-unit", 40)
    assert compare_stores(records, records[::-1], records[::2] + records[1::2], summary, "acceptance-unit", 40) == summary
    assert summary["shots"] >= summary["home_score"] + summary["away_score"]
    assert summary["completed_passes"] <= summary["pass_attempts"]


@pytest.mark.parametrize("mutation", ["duplicate", "missing", "wrong_id", "bad_payload", "wrong_summary"])
def test_rejects_bad_counts_payloads_or_summary(records, mutation):
    summary = recount(records, "acceptance-unit", 40)
    archive = deepcopy(records)
    if mutation == "duplicate":
        archive[-1] = archive[0]
    elif mutation == "missing":
        archive.pop()
    elif mutation == "wrong_id":
        archive[0]["simulation_id"] = "other"
    elif mutation == "bad_payload":
        archive[0]["calibration_source"] = "changed despite identical counts"
    else:
        summary["shots"] += 1
    with pytest.raises(ValueError):
        compare_stores(records, records, archive, summary, "acceptance-unit", 40)


def test_pagination_requires_progress_and_reads_past_last_page(records):
    calls = []
    def fetch(path):
        calls.append(path)
        return records[:20] if len(calls) == 1 else records[20:] if len(calls) == 2 else []
    assert read_events(fetch, "acceptance-unit", 40) == records
    assert calls[-1].endswith("after=40")
    with pytest.raises(ValueError, match="cursor"):
        read_events(lambda path: records[:20], "acceptance-unit", 40)
    with pytest.raises(ValueError, match="more events"):
        read_events(lambda path: records, "acceptance-unit", 39)
