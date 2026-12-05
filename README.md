# Football Analytics Platform

Team 1 – Stucanii · Deliverable 3, weeks 11–12. Historical La Liga results and event statistics are served alongside a separate monitor for fictional matches. This workspace has a verified three-match offline cache. On a fresh checkout, setup downloads a private copy from pinned source revisions. Raw datasets are excluded from Git and published image layers.

**Evidence from this workspace.** The source audit reconciled 380 of 380 fixture scores and inspected 9,687 events. Docker Compose configuration passed. Container builds and live integration still require a Docker Desktop rehearsal. See [D3 progress and test evidence](docs/D3_PROGRESS.md).

## Windows quick start

Use PowerShell in this directory with Docker Desktop running Linux containers through WSL2. A planning estimate is 4 CPU cores, 6–8 GB available to Docker and 8 GB free disk for images and the quick lake. These are starting estimates. First build needs internet for images, Python packages, Java, Maven artifacts and the Grafana plugin. The offline option covers football data after setup prepares the source cache.

```powershell
.\scripts\setup.ps1
.\scripts\demo.ps1 -Offline -SimulationId classroom-01
.\scripts\smoke_test.ps1 -SimulationId classroom-01 -Count 90 -Replay
.\scripts\stop.ps1
```

Setup creates a local .env from .env.example, builds the images, verifies the private source cache and runs pytest. Demo prepares the historical data, runs Spark batch, starts the services, publishes 90 seed-7 events, then polls the REST summary. Replay restarts the stream worker and publishes the same prefix plus one event. Expected unique count after replay is 91. Use a fresh simulation ID for each new match. Use the same calibration file for controlled replay.

Open [API docs](http://localhost:8000/docs), [historical dashboard](http://localhost:3000/d/liga-history) and [simulation dashboard](http://localhost:3000/d/fictional-match). Reload the simulation dashboard after its first processed batch to populate the selector. Anonymous Grafana viewing and the unauthenticated API are for local classroom use. Published ports bind to loopback.

## Manual commands and operating modes

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose --profile jobs config --quiet
docker compose build api batch grafana
docker compose run --rm jobs python -m football.fixture_cache
docker compose run --rm jobs python -m pytest -q
docker compose run --rm jobs python -m football.ingest --limit 3
docker compose run --rm jobs python -m football.audit
docker compose run --rm batch
docker compose up -d api grafana
Invoke-RestMethod http://localhost:8000/api/historical/overview
Invoke-RestMethod http://localhost:8000/api/historical/teams/220
docker compose up -d stream
docker compose run --rm producer --simulation-id classroom-02 --seed 7 --max-events 90 --interval 0.6
docker compose logs --tail 30 stream
docker compose exec kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server kafka:9092 --topic football.synthetic.events.v1
docker compose exec mongo mongosh football --quiet --eval 'db.simulation_summaries.find().toArray()'
.\scripts\smoke_test.ps1 -SimulationId classroom-02 -Count 90 -Replay
docker compose stop
.\scripts\start.ps1
```

The verified run uses the CSV. If you have an entitled football-data.org account, set FOOTBALL_DATA_API_KEY in the local .env. Ingestion also attempts the finished 2015/16 PD match endpoint, preserves its JSON and reports exact API join coverage when accessible. The authenticated request has not been run here. Ingestion tries the Football-Data publisher first. Cached original files and the private source snapshot permit repeat runs. Use `--offline` to skip HTTP and `--full` only for an intentional full-season download. Quick mode loads complete fixture metadata and three detailed event/lineup pairs. Full event coverage and disk usage have not been tested. Run one ingestion/batch writer at a time. Stop the stream while running batch on a memory-constrained laptop.

Inspect data/raw, data/manifest.json, data/selection.json, data/validation.json, data/calibration.json, data/curated and data/synthetic. Mongo, Kafka, Grafana and stream checkpoints use named volumes. Stopping or recreating services preserves these. **Reset warning:** deleting volumes or the bind-mounted data directory discards evidence and may desynchronize Kafka offsets and Mongo. Replays use an existing simulation ID and checkpoint. A fresh classroom run only needs a new ID.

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
