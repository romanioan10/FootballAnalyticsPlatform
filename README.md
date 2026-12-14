# Football Analytics Platform

Team 1 – Stucanii · Deliverable 3, weeks 11–12. Historical La Liga results and event statistics are served alongside a separate monitor for fictional matches. Fresh setup prepares a private three-match offline cache from pinned revisions. This workspace has completed a [full-season run](docs/FULL_SEASON.md): all 380 event/lineup pairs, 1,295,354 events and 546 player/team rows. Raw datasets are excluded from Git and published image layers.

**Evidence from this workspace.** All 380 fixture results matched the official LaLiga archive and the existing CSV/metadata. The full source audit, Spark/typed Parquet read-back, all team/player views in Mongo and REST, official history/form recounts, live Grafana and a recalibrated stream passed. [Full-season evidence](docs/FULL_SEASON.md) includes measured resource use and source limitations; earlier checks remain in [D3 progress](docs/D3_PROGRESS.md). Fresh-machine reproduction and joint student UX review remain pending.

## First run on Windows

**Prefer clicking to typing?** Double-click [`run.cmd`](run.cmd), then choose **1** to start/resume or **2** for a new live match. Start Docker Desktop first. The launcher prepares missing images and initializes history only if no published history exists. It preserves existing historical coverage. See the [beginner startup tutorial](docs/STARTUP_TUTORIAL.md), [step-by-step data walkthrough](docs/DATA_WALKTHROUGH.md), and [presentation](docs/presentation/index.html) with presenter notes. VS Code tasks and an IntelliJ Compose resume configuration are included; the tutorial explains their different roles.

Run the steps below from the folder containing `docker-compose.yml`. If your prompt says **MINGW64**, use the **Git Bash** commands. If it starts with **PS**, use the **PowerShell** commands. Both use the same Docker stack. Choose one shell and run one step at a time.

### 1. Check Docker Desktop

Start Docker Desktop with the Linux container engine. Run these commands in either shell:

```sh
docker version
docker compose version
```

The first command checks the connection to the engine. Continue when you see both **Client** and **Server**, with Linux under Server. The second prints the Compose version. Your machine needs internet on first setup for images, Python packages, Java, Maven dependencies, the Grafana plugin and the private source cache. Allow roughly 4 CPU cores, 6–8 GB of Docker memory and 8 GB of disk as an initial planning estimate.

### 2. Build the images and test the setup

**Git Bash**

```bash
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/setup.ps1
```

**PowerShell**

```powershell
.\scripts\setup.ps1
```

Setup creates `.env` if needed, validates Compose, builds the application, Spark and Grafana images, verifies the nine private source files and runs the application tests. It then starts MongoDB, checks its connection, and runs the batch, recovery and historical integration tests in the Spark image. Integration tests use temporary directories and disposable test databases. Wait for both pytest **passed** summaries; the Spark checks must not be skipped. If a build, download or test fails, fix the first reported error and rerun setup. In the Git Bash command, `-File` passes the script to Windows PowerShell, `-NoProfile` skips personal startup settings and `-ExecutionPolicy Bypass` applies only to that process. The same launcher works from PowerShell if its script policy blocks direct invocation.

### 3. Load the data and start a match

**Git Bash**

```bash
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/demo.ps1 -Offline -SimulationId first-demo
```

**PowerShell**

```powershell
.\scripts\demo.ps1 -Offline -SimulationId first-demo
```

Use a fresh simulation ID if you have already used `first-demo`. Substitute that ID throughout the remaining steps. Leave this terminal running while you open the dashboards. The script runs these stages in order:

| Stage | What the command does | What to look for |
|---|---|---|
| Ingestion | Reads the verified local cache. `-Offline` applies to football source downloads. | The selection lists three match IDs. The manifest in `data/manifest.json` identifies the sources. |
| Batch | Spark processes season fixtures and the three event files, writes Parquet and publishes historical views to MongoDB. | Wait for the batch job to finish. Its source comparison is in `data/validation.json`. |
| Services | Starts MongoDB, Kafka, topic initialization, FastAPI, Grafana and the stream worker. | When the terminal prints **Open Synthetic Match Monitor**, go to step 4 immediately. |
| Producer and smoke test | Sends 90 fictional events with seed 7 at 0.6-second intervals. The smoke test waits for Spark, queries each Grafana panel and independently compares REST, Mongo and Parquet events and totals. | On success the terminal prints the simulation summary with `"events": 90` and saves `data/acceptance/<id>.json`. A thrown error identifies the failed check. |

### 4. Open Grafana while events are arriving

| Open in your browser | What to do |
|---|---|
| [Historical La Liga 2015/16](http://localhost:3000/d/liga-history) | Select a team, then search **Player (processed sample)** by name or ID for individual shots, passes and completion. No processed players means no sample coverage for that team. Real Madrid's season table has 38 matches and 90 points. Use **Through date** and **Recent form: last N matches** for form/history; these controls do not change full-season totals or sampled player statistics. |
| [Synthetic Match Monitor](http://localhost:3000/d/fictional-match) | After the first Spark batch, reload the page and select `first-demo` from the fictional match selector. Watch the event count on successive 5-second refreshes. If you open it after publication finishes, the final count stays at 90. |
| [Simulation JSON](http://localhost:8000/api/simulations/first-demo) | Compare the score and event count with Grafana. Use your chosen ID in the URL. |
| [API docs](http://localhost:8000/docs) | Expand a historical endpoint and choose **Try it out → Execute** to inspect the data behind the dashboard. |

Grafana allows anonymous viewing. The URLs above use the default ports from `.env.example`. If a page stays empty, run `docker compose ps -a` in a second terminal to inspect service state. The one-time `topic` service can exit successfully. Use `docker compose logs --tail 50 stream api grafana` to see recent processing, API and dashboard errors.

### 5. Test recovery and duplicate handling (optional)

After step 3 prints the 90-event summary, leave the services running and run **one** of these commands with the same ID:

**Git Bash**

```bash
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/smoke_test.ps1 -SimulationId first-demo -Count 90 -Replay
```

**PowerShell**

```powershell
.\scripts\smoke_test.ps1 -SimulationId first-demo -Count 90 -Replay
```

`-Count 90` is the expected **starting** count. `-Replay` restarts the stream worker and sends the original 90 events plus one new event. Success is a final summary with **91 unique events** and matching score, shot, pass and foul totals. Keep the same seed and calibration. After a successful replay, use `-Count 91` **without** `-Replay` to inspect that result again.

### 6. Stop now or resume later

| Action | Git Bash | PowerShell |
|---|---|---|
| Stop services after the demo. Data and checkpoints persist. | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/stop.ps1` | `.\scripts\stop.ps1` |
| Reopen existing dashboards another day. Start Docker Desktop first, run this command, then open the step 4 links. | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/start.ps1` | `.\scripts\start.ps1` |

Starting services resumes the existing data. To watch another match after resuming, run the **producer** command below with an unused ID. Rerun setup after changes to code or image dependencies.

For a paced 90-second run after setup and batch, use `./scripts/live_demo.ps1 -Seconds 90 -EventsPerSecond 1` in PowerShell. It creates a fresh simulation ID, publishes to Kafka, and waits for the event count in the Spark-backed API summary. See [Roman's verification commands and rehearsal results](docs/team/roman.md).

For automated replay and persistence acceptance after setup and historical batch, run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/rehearse.ps1 -Replay -CheckPersistence`. It creates a fresh seed-7 simulation, verifies 90 events, replays the prefix with one sentinel, then stops and restarts this stack without removing volumes and verifies the same 91 events again. Exact store comparisons use a settled snapshot; browser auto-refresh is a separate observation. See [acceptance scenarios](docs/ACCEPTANCE_SCENARIOS.md), [Petri's executed results](docs/team/petri.md) and the [planned presentation](docs/DEMO_SCRIPT.md).

To audit MongoDB rules after upgrading, run `docker compose run --rm jobs python -m football.mongo_schema`. To install them on an existing stack, append `--apply`; this audits records first and refuses invalid data or different custom rules. Normal batch/stream startup installs its own validators automatically. Setup runs the real Mongo validation tests after Mongo is healthy. See [collection rules and limits](docs/CONTRACTS.md#mongo-and-recovery).

## Run individual stages

The default demo still uses three historical fixtures. After preparing the larger cache, `scripts/demo.ps1 -Offline -HistoricalMatches 20` retains twenty. For measured 3/10/20 runs, source-to-API verification and calibration/replay boundaries, see [the larger-sample guide](docs/LARGER_SAMPLE.md).

Use this route to present one layer at a time or isolate a failing stage. After step 2 above, run rows 1–3 for historical dashboards. Continue with rows 4–5 to show a live simulation. These Docker commands work in either shell.

| Order | Command | Purpose and checkpoint |
|---|---|---|
| 1 | `docker compose run --rm jobs python -m football.ingest --offline --limit 3` | Select three cached event/lineup pairs and preserve the season metadata and CSV. Check `data/selection.json`. |
| 2 | `docker compose run --rm jobs python -m football.audit` | Validate joins and count the original events before running Spark. The checked snapshot gives 380 matched fixtures and 9,687 events. |
| 3a | `docker compose run --rm batch` | Start MongoDB as a dependency, run the historical Spark job and write views and generator calibration. Wait for the job to exit successfully. |
| 3b | `docker compose up -d api grafana` | Start the historical serving stack in the background. Open the [team 220 response](http://localhost:8000/api/historical/teams/220) and the historical dashboard. |
| 4 | `docker compose up -d stream` | Start the Kafka broker, initialize the topic and launch the Spark stream worker. Open the synthetic dashboard in a browser. |
| 5 | `docker compose run --rm producer --simulation-id second-demo --seed 7 --max-events 90 --interval 0.6` | Publish a separate fictional match. The seed fixes the event sequence, the limit caps publication and the interval is in seconds. Reload Grafana and select `second-demo`. |
| 6 | `docker compose logs --tail 30 stream` | Inspect recent micro-batch messages for the simulation ID and updated event counts. Run the step 5 smoke command with this ID to check replay, then use step 6 above to stop. |

`run --rm` starts a temporary job container and removes it when it finishes. Its writes to mounted storage persist. `up -d` leaves services running in the background.

**To inspect transport and storage directly**, use these optional commands in PowerShell after publishing events:

```powershell
# Print Kafka's end offset for each partition. This includes earlier simulations and replays.
docker compose exec kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server kafka:9092 --topic football.synthetic.events.v1
# Read the persisted per-match summaries from the football database.
docker compose exec mongo mongosh football --quiet --eval 'db.simulation_summaries.find().toArray()'
```

The verified run uses the CSV. If you have an entitled football-data.org account, set FOOTBALL_DATA_API_KEY in the local .env. Ingestion also attempts the finished 2015/16 PD match endpoint, preserves its JSON and reports exact API join coverage when accessible. The authenticated request has not been run here. Ingestion tries the Football-Data publisher first. Cached original files and the private source snapshot permit repeat runs. Use `--offline` to skip HTTP and `--full` only for an intentional full-season download. Quick mode loads complete fixture metadata and three detailed event/lineup pairs. Full event coverage and disk usage have not been tested. Run one ingestion/batch writer at a time. Stop the stream while running batch on a memory-constrained laptop.

Inspect data/raw, data/manifest.json, data/selection.json, data/validation.json, data/calibration.json, data/curated and data/synthetic. Mongo, Kafka, Grafana and stream checkpoints use named volumes. Stopping or recreating services preserves these. **Reset warning:** deleting volumes or the bind-mounted data directory discards evidence and may desynchronize Kafka offsets and Mongo. Replays use an existing simulation ID and checkpoint. A fresh classroom run only needs a new ID.

## Historical team history and form

Review the preserved source quality without downloading or changing raw data:

```powershell
docker compose run --rm jobs python -m football.quality --compare-mongo
```

Build the jobs image after code changes and run ingestion/batch first. Omit `--compare-mongo` for source-only checks. JSON and Markdown reports are written under `data/`; failures return a nonzero exit code and coverage/provenance warnings remain explicit. See [data sources and quality rules](docs/DATA_SOURCES.md).

After rebuilding the application and Spark images and running the offline ingestion/batch stages, inspect these routes in `/docs` or PowerShell:

```powershell
Invoke-RestMethod 'http://localhost:8000/api/historical/teams/220/matches'
Invoke-RestMethod 'http://localhost:8000/api/historical/teams/220/form?window=5'
Invoke-RestMethod 'http://localhost:8000/api/historical/teams/220/form?window=5&as_of=2016-01-17'
```

The history uses all 380 official fixture results (760 team perspectives). Each team has 38 matches in this snapshot. Rows include opponent, venue, result, match points and cumulative points/goals. Form selects the most recent eligible matches and displays them oldest to newest. The optional date cutoff includes that day's fixtures. These results do not depend on the three-match detailed-event sample. A pre-upgrade batch generation returns 503 with rerun guidance on the new routes.

Run the reproducible historical check independently with:

```powershell
docker compose run --rm batch python -m pytest -q tests/test_historical.py
```

It performs two offline batches in isolated storage and verifies Parquet, Mongo counts, every team's history, API cutoffs/form and existing rankings. It does not replace the live demo dataset. Use the configured API port if it differs from 8000. Grafana integration examples are in [Gabi's note](docs/team/gabi.md).

## Troubleshooting

| Symptom | Check or action |
|---|---|
| Docker pipe denied | Run `docker version` in the user's Docker Desktop session and check that it returns a Server section. |
| Port already used | Change API_PORT, GRAFANA_PORT or KAFKA_PORT in .env and recreate the affected service. Use the new host port in browser URLs. Container addresses stay api:8000 and kafka:9092. |
| Build or Spark worker killed | Check Docker memory, free disk and service logs. Use the three-match mode and run one Spark workload at a time. |
| Kafka data source missing | Rebuild the batch image with Maven access. The build resolves Spark 3.5.7's Scala 2.12 connector. Check `docker compose logs stream topic kafka`. |
| Source returns 429 or internet unavailable | Ingestion retries with backoff and preserves valid cache entries. Run the offline quick command. Missing files outside the cached slice cause an error. |
| Infinity unavailable | Inspect the Grafana image build and `docker compose logs grafana`; confirm version 4.1.8 appears in Administration → Plugins. |
| Dashboard empty | Inspect /ready, the historical overview, /api/simulations and stream logs. Run batch or publish events, then reload the selector. Grafana's backend requests http://api:8000 inside Compose. Use panel Query Inspector for HTTP/parse failures. |

## Data credits and project notes

![StatsBomb](docs/statsbomb-credit.png)

Historical events, lineups, fixture metadata and the credit mark come from StatsBomb Open Data. Credit StatsBomb and include their mark when sharing work using these data. Review the provider terms before redistribution. Match-level results are credited to Football-Data.co.uk. The manifest identifies which CSV was used. [StatsBomb repository and terms](https://github.com/hudl/open-data) · [Football-Data Spanish league downloads](https://www.football-data.co.uk/spainm.php) · [Offline fixture provenance](fixtures/README.md)

[Architecture](docs/ARCHITECTURE.md) · [Contracts](docs/CONTRACTS.md) · [Metrics](docs/METRICS.md) · [Demo script](docs/DEMO_SCRIPT.md) · [Team responsibilities](docs/TASKS_D3.md) · [AI usage](docs/AI_USAGE.md)
