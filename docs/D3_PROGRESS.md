# D3 progress demonstration — weeks 11–12

**Current status.** Verified from original source bytes through the offline quality report. The live Compose demonstration awaits access to a Docker engine. Final slides, report, multi-machine testing and full-season event processing sit outside the demonstrated scope.

## Requirements and decisions

All five files in docs/reference were read using pdftotext and DOCX XML extraction. The local lecturer brief and Romanian aid omit the “(1)” suffix used in the task. The lecturer brief requires implemented components, current functionality, preliminary analytics and progress against plan at D3. The pipeline slides distinguish ingestion, storage, batch/speed processing and analytics. D1 identifies six role owners and the football use case. D2 specifies a file lake, separate workloads and the serving stack. Its accepted fictional-match design takes precedence over the aid's chronological replay example.

The lecturer specifies teams of 3–5; the accepted proposal names six. Petri owns confirmation with the lecturer. D1's 380-match season scope was independently checked against the complete 11/27 metadata. Detailed events were verified for three fixtures only. No authenticated football-data.org historical access was supplied. Its v4 response adapter was exercised with a unit-test payload.

| D2 target | Implementation | Evidence from this session | Pending |
|---|---|---|---|
| Establish sources and identifiers | Retry/cache importer, SHA-256 manifest, private offline source cache, exact date/home/away mapping | 380 metadata entries marked available, 20 teams, 380/380 matched CSV results | Fetch direct publisher bytes and compare to mirror |
| Historical analysis | Validating source audit, Spark transformation, partitioned matches/events and indexed team/player views | Independent raw audit counted 9,687 events, 76 shots, 2,984 passes, 2,265 completions. Real Madrid earned 90 points from 28/6/4 | Run Spark job and compare returned team and league totals |
| Generate and transport events | Seeded generator, pooled/team calibration and KRaft topic | Prefix determinism and invalid payload tests passed | Measure Kafka offsets before and after production |
| Speed processing and recovery | Structured Streaming Kafka source, v1 parsing, quarantine, distinct Mongo events, Spark aggregates, Parquet archive and checkpoint | Docker Desktop run on 2026-12-06 ([details](team/tudor.md)). Restart replay: 181 Kafka messages became 91 Mongo events and 91 Parquet rows, and REST totals matched a recount. Four injected bad messages were quarantined with reasons and not counted. A hard kill mid-run recovered 120/120 events 17 s after restart. Five Spark+Mongo stream tests passed and caught two deliberate bugs. | Multi-partition topic; recovery latency at the 1,800-event cap |
| Serving and dashboards | Typed REST endpoints, two provisioned Infinity dashboards and panel-query smoke | All six panel routes and selected columns checked against API declarations. Compose configuration validated | Run API tests in built image and capture populated panels on two refreshes |
| Demonstration | PowerShell setup, start, demo, stop and smoke helpers, six contribution notes | PowerShell parsing passed for all helper files | Second student rehearses on Docker Desktop |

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

`docker compose --profile jobs config --quiet` exited 0 with a warning about denied access to the user's Docker config. `docker version` printed client 29.1.3 and denied access to the engine named pipe. `docker compose build api` failed accessing buildx instances. Direct curl requests to raw.githubusercontent.com and www.football-data.co.uk returned HTTP 000; the GitHub connector retrieved original StatsBomb bytes and a preserved copy of the Football-Data CSV. PyPI was unreachable. The local interpreter reported “No module named pytest” for `python -m pytest -q`. No Spark, Kafka, Mongo, REST or Grafana runtime result is recorded. CPU, memory, full-season throughput and image pulls remain unmeasured.

The Spark documentation specifies the Scala 2.12 connector for the selected 3.5.7 release. Infinity v4.1.8 declares support for Grafana 11.6.11. Registry endpoints could not be verified by pulling images. [Spark integration guide](https://spark.apache.org/docs/3.5.7/structured-streaming-kafka-integration.html) · [Infinity release manifest](https://github.com/grafana/grafana-infinity-datasource/blob/v4.1.8/src/plugin.json)
