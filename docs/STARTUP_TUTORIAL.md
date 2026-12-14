# Startup tutorial: from a closed laptop to a running demo

This guide is for someone who has never used Docker, Spark, Kafka or Grafana. You can run the app with a menu. The commands in the older README remain available for investigating individual stages.

## 1. Understand what you are starting

The app is a group of cooperating programs. Docker Desktop runs them in Linux containers, which package each program with its dependencies. Compose reads `docker-compose.yml` and connects those containers.

You open **Grafana** to see football statistics. **FastAPI** supplies its data. **MongoDB** stores the results. **Spark** calculates historical statistics and processes fictional live events. **Kafka** holds those live messages until Spark consumes them. You do not need to install Python, Java, Kafka, MongoDB, Spark or Grafana individually on Windows.

An **image** is a reusable package. A **container** is a running instance of it. A **volume** keeps data after a container stops. A **job** finishes its task and exits. A **service** keeps running to answer requests or process new messages.

## 2. Prepare the machine once

1. Install Docker Desktop if needed, using its Windows installation guidance. Enable its Linux engine and any virtualization/WSL prerequisites it requests.
2. Open Docker Desktop and wait for its engine to show that it is running. Leave it open during the demonstration.
3. Keep the whole repository together, including `scripts`, `docker`, `football`, `fixtures` and `docker-compose.yml`.
4. Allow internet access for the first setup. It downloads container images, packages, the Spark Kafka connector, the Grafana plugin and the small verified source cache. The offline source mode does not eliminate these initial downloads.
5. As a starting estimate, allow 4 CPU cores, 6–8 GB of Docker memory and 8 GB of free disk. Actual needs depend on the dataset and other applications. Use the small sample for a first presentation.

## 3. Start with the menu

Double-click **`run.cmd`** in the project root. Choose **1: Start / resume dashboards**.

The launcher performs this sequence:

| Step | What happens automatically | What you should see |
|---|---|---|
| Docker check | Checks engine connectivity, Linux mode and Compose configuration. Creates `.env` from `.env.example` if missing. | An actionable error if Docker is unavailable. |
| First-time setup | If a required image is missing, runs the existing setup script. Builds images, prepares the cache, runs application tests and Mongo/Spark integration tests. | Test results. First setup takes longer than daily startup. |
| Serving services | Starts MongoDB, FastAPI and Grafana and waits for their health checks. | Containers start and become healthy. |
| Historical data | Asks the API whether historical results already exist. If so, reuses them. If empty, stops the stream and runs a batch. It reuses an existing `data/selection.json`; otherwise prepares the cache and selects three detailed matches offline. | A printed fixture count and event-covered match count. |
| Streaming services | Starts Kafka, the one-time topic initializer and Spark Streaming. | A message that services started. Spark still needs time for its first micro-batch. |
| Browser | Opens both dashboards using the actual mapped ports. | Historical La Liga and Synthetic Match Monitor tabs. |

The launcher stops on errors. Read the first error before choosing Setup or retrying. It never resets volumes automatically. If Windows hides file extensions, the file may appear simply as **run**, with a Windows Command Script type.

On a new checkout, the historical table covers **380 fixtures**, but detailed event metrics initially cover **three matches**. A checkout with already-published history keeps its existing coverage. The menu does not rerun the three-match demo over it.

The launcher exits after starting the background services. Closing its successful console window leaves the app running. Docker Desktop must remain running.

## 4. Check the historical dashboard

Open the **Historical La Liga 2015/16** tab. With default ports, it is `http://localhost:3000/d/liga-history`.

1. Select **Real Madrid**. Its season summary should show **38 matches and 90 points** for this source snapshot.
2. Find the event coverage indicator. Explain that shots, passes and player totals cover the processed detailed matches. A team with no detailed coverage has unknown event totals rather than invented zeroes.
3. Select a processed player. The player list can be empty for a team outside the detailed sample.
4. Change **Through date** and **Recent form: last N matches**. These control the history/form views. They do not change the full-season table or the detailed player sample.

Default API explorer: `http://localhost:8000/docs`. Open `GET /api/historical/overview`, choose **Try it out**, then **Execute**. This shows the JSON data behind the dashboard without requiring a terminal command.

## 5. Show a new live match

Double-click `run.cmd` again and choose **2: Start a new live match**. Run one launcher action at a time.

The action starts/resumes services, prints an unused `live-...` simulation ID, and sends **90 fictional events at up to one event per second**. Leave its console open until it reports the final summary. The generation and transport can take longer than 90 seconds when acknowledgments or processing are slow.

In **Synthetic Match Monitor**, reload the page after the first Spark batch, choose that exact new ID, and watch the event counter. The dashboard refreshes every five seconds. Spark also checks for work on a five-second trigger, so visibility has a delay and is not guaranteed within five seconds. The final counter should reach **90**. This demo compresses fictional match time, so 90 published events do not imply a completed 90-minute match.

The launcher uses `scripts/live_demo.ps1`, which waits for the Spark-backed API summary. It checks final event count. The deeper replay, Grafana-query and three-store acceptance checks remain in `scripts/smoke_test.ps1` and `scripts/rehearse.ps1`.

The historical and synthetic dashboards answer different questions. Live events are generated examples. They do not change the real 2015/16 season results.

## 6. Stop and resume

Choose **4: Stop services** in `run.cmd`. Docker keeps the historical data, Kafka log, simulation records and stream checkpoint. The next day, start Docker Desktop and choose **1** again.

To show changing numbers again, choose **2** for a new simulation. An old match keeps its final totals. Use the menu's Stop action to shut down the app; stopping an IDE task or closing a console does not reliably stop detached containers.

## 7. Use a run configuration in your editor

### IntelliJ IDEA

The repository includes `.run/Football Analytics.run.xml`, named **Football Analytics - Resume services**. It uses IntelliJ's Docker Compose integration, which is present in the installed IDEA distribution. It starts the six persistent/initialization services and reuses their data.

1. Complete initial startup through `run.cmd` so images and historical views exist.
2. Open the repository root in IDEA. Enable its Docker plugin if disabled.
3. In **Settings → Build, Execution, Deployment → Docker**, create or select a working Docker Desktop connection. The shared configuration names this connection **Docker**. If your connection has a different name, select it in **Run → Edit Configurations**.
4. Select **Football Analytics - Resume services** in the run dropdown and click the green Run button. If IDEA does not discover it, create a **Docker → Docker Compose** configuration, choose the root `docker-compose.yml`, and select `mongo`, `kafka`, `topic`, `stream`, `api`, and `grafana`.
5. Open the dashboard links above. Use `run.cmd` option 2 when you want a new live match, and option 4 to stop services while retaining data.

This Compose configuration resumes services. Initial source loading and tests belong to the launcher. Docker connection names are local IDE settings, so a first-time connection selection may be necessary. The XML was structurally checked here; an actual IDEA launch still needs verification in the user's Docker Desktop session.

If you prefer the full launcher inside IDEA, create an External Tool with Program `C:\Windows\System32\cmd.exe`, Arguments `/c ""$ProjectFileDir$\run.cmd" -Action Start"`, and Working directory `$ProjectFileDir$`. It invokes the same complete startup action. Use `Live` instead of `Start` for a new match.

### Visual Studio Code

The shared `.vscode/tasks.json` contains **Football: Start app**, **New live match**, **Setup and test**, **Stop app**, and **Status**. Choose **Terminal → Run Task** and select an action. **Ctrl+Shift+B** runs the default Start task. These tasks call the full PowerShell launcher and require no VS Code extension or local Python installation.

### Optional single command

From PowerShell in the repository root:

```powershell
.\run.cmd -Action Start
```

Other supported actions are `Live`, `Setup`, `Stop`, `Status`, `Logs`, and `Presentation`. Add `-NoBrowser` when you want to open dashboard tabs yourself. The menu is the easiest route for beginners.

## 8. Know when to rebuild

Choose **3: Setup / rebuild and test** after changing Python code, dependencies or Dockerfiles. Then choose Start. Startup checks for missing image names, not whether existing images contain your latest source changes. Dashboard files are mounted from the repository, but Grafana may need a restart/reload to apply provisioning changes.

The existing `scripts/demo.ps1` intentionally performs ingestion and batch processing each time. Use it when teaching those stages individually. The menu's Start action provides the resume workflow.

## 9. Troubleshoot with the menu

| Symptom | Action and explanation |
|---|---|
| Docker unavailable or pipe denied | Open Docker Desktop in your Windows session, wait for the Linux engine, then retry. An agent's restricted session can fail even while your own terminal works. |
| A port is already in use | Edit `API_PORT`, `GRAFANA_PORT` or `KAFKA_PORT` in `.env`, then Start again. Use the printed URLs. The browser defaults above assume 8000/3000. |
| Source cache download fails | Check internet access and choose Setup again. Offline ingestion works only once the required verified files exist. |
| Batch fails with an existing selection | Choose Logs and inspect the first job error. The launcher preserves your selection. Restore its missing raw files or intentionally ingest a supported sample using the stage commands in README. |
| Historical dashboard empty | Choose Status, then Logs. Check `/api/historical/overview` in the API explorer. `/ready` proves Mongo connectivity, not that a dataset has been loaded. |
| Synthetic selector empty | Choose New live match. Wait for Spark's first batch and reload the page before selecting the printed ID. |
| topic is Exited (0) | Expected. This job creates Kafka's topic and then finishes successfully. |
| Slow Spark or killed container | Give Docker more memory or close other workloads. Run one batch writer and one stream worker. Avoid running Setup or a historical batch during a live presentation. |
| Need more detail | Choose recent Logs. They print the last 80 lines for stream, API and Grafana. Status shows all service states. |

Keep the `data` directory and Docker named volumes. Deleting them discards evidence and can break the relationship between Kafka offsets and stored results. Ordinary startup, shutdown and new simulation IDs do not require a reset.

## 10. A five-minute presentation rehearsal

1. Before the audience arrives, complete Setup and Start, check historical coverage and open the presentation through menu option 7.
2. Show the data-flow slides. Describe each program by the job it performs.
3. Show Real Madrid's season results and a player's sample coverage in Grafana.
4. Choose New live match and select its ID. Explain one event's journey through Kafka, Spark, MongoDB and the API as the count grows.
5. Show the same simulation in the API explorer. Explain that Grafana displays values supplied by the API.
6. Wait for the final 90-event summary. Stop through the menu after the session.

Validation for this change: launcher control flow can be checked without Docker with `tests/verify_launcher_unit.ps1`. Live Docker startup and an IDE click could not be exercised from this restricted agent session. This is separate from the earlier dataset verification documented in `FULL_SEASON.md`.
