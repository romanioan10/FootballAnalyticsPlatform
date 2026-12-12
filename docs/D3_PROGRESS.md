# D3 progress demonstration — weeks 11–12

**Current status.** Historical ingestion, Spark, Parquet, Mongo and REST checks have completed ([Gabi's evidence](team/gabi.md)). Streaming restart, quarantine and hard-kill recovery were rehearsed ([Tudor's evidence](team/tudor.md)). The historical team timeline/form extension and reproducible integration checks are described in Gabi's note. Maria's source review and Petri's acceptance work are recorded below. Fresh-machine testing, joint student UX review, final slides/report and full-season detailed-event processing remain pending.

## Requirements and decisions

All five files in docs/reference were read using pdftotext and DOCX XML extraction. The local lecturer brief and Romanian aid omit the “(1)” suffix used in the task. The lecturer brief requires implemented components, current functionality, preliminary analytics and progress against plan at D3. The pipeline slides distinguish ingestion, storage, batch/speed processing and analytics. D1 identifies six role owners and the football use case. D2 specifies a file lake, separate workloads and the serving stack. Its accepted fictional-match design takes precedence over the aid's chronological replay example.

The lecturer specifies teams of 3–5; the accepted proposal names six. Petri owns confirmation with the lecturer. D1's 380-match season scope was independently checked against the complete 11/27 metadata. Detailed events were verified for three fixtures only. No authenticated football-data.org historical access was supplied. Its v4 response adapter was exercised with a unit-test payload.

| D2 target | Implementation | Evidence from this session | Pending |
|---|---|---|---|
| Establish sources and identifiers | Retry/cache importer, SHA-256 manifest, private offline cache, exact joins and source-quality CLI | The larger-sample follow-up verified 43 manifest entries, 380 fixtures and exact joins, plus 20 event/lineup pairs. Publisher/mirror bytes differ but all 380 parsed result rows agree. The original nine raw entries remain unchanged. [Current evidence](LARGER_SAMPLE.md); [original Maria review](team/maria.md) | Human source review; full-season event coverage and limits beyond the measured sample |
| Historical analysis | Source audit, Spark metrics, typed/read-back Parquet, indexed views, history/form API and Grafana panels | Measured 3/10/20 jobs passed; current twenty-match Parquet has 380 fixtures and 67,707 events, one file each. Independent source recounts matched all 20 team views/overview and 324 player rows in Mongo/REST. Season results and 760 history rows stay complete. [Measurements and verification](LARGER_SAMPLE.md) | Full-season event/resource measurements; repeated/distributed performance tests |
| Generate and transport events | Seeded generator, pooled/team calibration and KRaft topic | Prefix determinism and invalid payload tests passed | Measure Kafka offsets before and after production |
| Mongo schema validation | Eight collection validators, non-destructive preflight/audit CLI and automatic writer initialization | All 1,546 existing demo records passed; all eight strict/error settings audited successfully. Full suite: 83 passed, including 28 real-Mongo cases. Fresh Kafka simulation `schema-a922139f` passed updated panel/store/schema smoke with 20 exact events. [Evidence](team/gabi.md) | Validation spans single documents; multi-store/cross-document consistency still relies on the existing writer/recovery design |
| Speed processing and recovery | Structured Streaming Kafka source, v1 parsing, quarantine, distinct Mongo events, Spark aggregates, Parquet archive and checkpoint | Docker Desktop run on 2026-12-06 ([details](team/tudor.md)). Restart replay: 181 Kafka messages became 91 Mongo events and 91 Parquet rows, and REST totals matched a recount. Four injected bad messages were quarantined with reasons and not counted. A hard kill mid-run recovered 120/120 events 17 s after restart. Five Spark+Mongo stream tests passed and caught two deliberate bugs. | Multi-partition topic; recovery latency at the 1,800-event cap |
| Serving and dashboards | Typed REST endpoints, 16-panel historical and nine-panel synthetic Infinity dashboards with history/form and player controls | Searchable player selection and statistics, four readable exact KPI cards, table widths and the coverage banner were verified in the actual browser. All 23 data targets/five query variables passed, including team/player switching and stale/empty states. Earlier runtime evidence remains in the contribution notes. [Current UX evidence](team/yasmine.md) | Joint student UX review and clean-machine reproduction |
| Demonstration | PowerShell setup, start, demo, stop, exact three-store smoke and fresh-ID replay/persistence rehearsal; acceptance scenarios, requirements mapping, six-presenter script and individual Q&A | 45 app/source/acceptance tests and 10 Spark integration tests passed on 2026-12-12; PowerShell verifier unit checks passed. Actual rehearsal results and failures are recorded in [Petri's note](team/petri.md). [Traceability](REQUIREMENTS_TRACEABILITY.md) | Second student rehearses on a clean Docker Desktop machine; human presentation timing and individual understanding |

## Reproducing the evidence

From the repository root, this environment used the bundled interpreter in place of a global Python. These commands exercise source and contract code only.

```powershell
$python = "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
& $python -m football.ingest --offline
& $python -m football.audit
& $python -m unittest discover -s tests -p test_baseline.py -v
& $python -m compileall -q football tests
docker compose --profile jobs config --quiet
```

Ingestion selected 3825739, 3825848 and 3825895. The season CSV had 380 rows, and the audit reported zero unresolved fixtures. Example 3825739, 17 January 2016, Real Madrid 5–1 Sporting Gijón, matched both sources. The compressed StatsBomb fixture occupies 817,606 bytes. Eight offline unit tests passed using Python 3.12.14 and Pydantic 2.14.1. The supported application environment is the pinned container environment.

During the initial restricted session, Compose configuration passed but Docker engine/buildx access was denied. Direct source requests and PyPI were unavailable; the GitHub connector retrieved original StatsBomb bytes and a preserved CSV mirror. Local Python also lacked pytest. Those were initial environment limitations, not the current runtime status: subsequent Docker results are recorded in the team notes above. The combined Gabi/Tudor merge was tested with 28 passing tests and no skips. Full-season throughput and multi-machine performance remain unmeasured.

The Spark documentation specifies the Scala 2.12 connector for the selected 3.5.7 release. Infinity v4.1.8 declares support for Grafana 11.6.11. The original review could not verify registry pulls. On 2026-12-12, the pinned images/plugin were built or pulled and exercised in Petri's real Docker checks; this does not establish a fresh-machine result. [Spark integration guide](https://spark.apache.org/docs/3.5.7/structured-streaming-kafka-integration.html) · [Infinity release manifest](https://github.com/grafana/grafana-infinity-datasource/blob/v4.1.8/src/plugin.json)
