# Acceptance scenarios

Run from the repository root in PowerShell; use the README's process-scoped launcher when script execution is disabled. Start Docker Desktop's Linux engine first. Preserve existing volumes and raw files. Use a fresh simulation ID; reusing a different seed/calibration under an old ID is a conflicting replay, not a new match.

| ID | Scenario and command | Pass condition | Execution mode / limits |
| --- | --- | --- | --- |
| A01 | New checkout: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1` | Images/cache prepared, app and Spark/Mongo tests pass without hidden integration skips | Automated setup; fresh-machine operation still needs a second student. Isolated historical tests cover empty lake/database, not a new Docker Desktop installation. |
| A02 | `docker compose run --rm jobs python -m football.ingest --offline --limit 3`, then `python -m football.quality` through jobs | Selected original files and hashes valid; report exit 0 with explicit warnings | Automated, real preserved bytes. No network request in offline mode. |
| A03 | `docker compose run --rm batch python -m pytest -q tests/test_historical.py tests/test_batch.py` | Both batches yield typed Parquet, stable Mongo views/generation, correct source counts/history, tested rollback | Automated in temporary storage and disposable databases; leaves demo data intact. |
| A04 | Start API; inspect `/ready`, `/api/historical/teams/220`, `/matches`, `/form?window=5&as_of=2016-01-17` | 38 fixtures and 90 points from the source audit; inclusive cutoff; unknown team 404, invalid query 422, old history generation 503 | API tests plus real HTTP smoke. Use configured API port, not an assumed host port. |
| A05 | `scripts/verify_grafana.ps1 -SimulationId <settled-id>` | All panel/query-variable values agree with REST; player labels/IDs, two players, another team and missing/stale/empty selections pass. Controlled inline cases check missing names and zero-attempt null percentages without changing real data. | Automated live queries. In the browser, search players by name/ID, switch team and confirm the old player clears; inspect exact KPIs, percentages and the empty-team message. |
| A06 | `scripts/rehearse.ps1 -SimulationId <fresh-id>` | New events pass through Kafka and Spark; REST, Mongo events/summary and Parquet agree on exact payloads and independently recounted totals | Automated, seed 7, default 90 events at 0.6 s. Produces synthetic data only. |
| A07 | Run a longer paced producer; `scripts/verify_grafana.ps1 -SimulationId <same-id> -ObserveRefresh` | Repeated Infinity event queries increase and do not exceed subsequent REST count | Automated data refresh. Separately observe at least two browser auto-refreshes; backend polling is not proof of the browser timer. |
| A08 | `scripts/smoke_test.ps1 -SimulationId <seed-7-id> -Count 90 -Replay` | Restart + replayed prefix + sentinel leave 91 distinct matching events across all three stores | Automated; keep original seed/calibration. Count is the starting count. A second replay needs its new starting count. |
| A09 | `python -m pytest -q tests/test_quality.py tests/test_acceptance.py tests/test_api.py` in the jobs image; `test_stream.py` in Spark image | Malformed/missing/duplicate inputs fail visibly; invalid stream messages are quarantined and excluded; wrong payload/counter/cursor is rejected | Deliberate corruptions are isolated test data. These tests are not a claim that invalid Kafka messages were injected during the current live rehearsal. |
| A10 | Run `tests/test_roman.py` and the offline source check | Retry, malformed optional API, publisher/mirror comparison and interrupted-cache cases pass; valid offline files reused | Controlled unit HTTP responses plus real offline cache. Does not verify current publisher access or first image pulls without internet. |
| A11 | `scripts/rehearse.ps1 -SimulationId <fresh-id> -Replay -CheckPersistence` | After stop/start, the settled summary is unchanged; frame checks and exact three-store recount pass again | Stops only this Compose stack's services; preserves volumes/checkpoint/raw data. No reset or `down -v`. |
| A12 | Open dashboards before any simulation exists; select an absent simulation / unobserved historical team | Instructions remain visible; absence is not a fabricated 0–0 match; event metrics remain unavailable rather than zero | Missing/empty selection is automated in Grafana verifier. A truly empty full-stack UI requires a separate isolated project/fresh environment, not deleting current volumes. |

## Useful commands

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/rehearse.ps1 -Replay -CheckPersistence
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tests/verify_smoke_unit.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tests/verify_grafana_unit.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/verify_grafana.ps1 -StaticOnly
docker compose run --rm batch python -m football.verify_simulation --simulation-id <settled-id> --expected-count 91
```

The independent simulation verifier validates wire events, complete sequence, fixed participants, monotonic match clock, IDs and every persisted payload. It recounts score/shots/passes/fouls/latest minute and compares the REST and stored summaries. It writes `data/acceptance/<id>.json` and exits nonzero on any failure. Missing network/parser/storage errors are failures; smoke polling retries only a not-yet-created simulation's 404. Settled snapshots are required for exact three-store comparison.

Keep output/logs under ignored `data/acceptance`; record command, ID, count, actual result and remaining manual checks in the team note. Do not copy planned expectations into an observed-results column.
