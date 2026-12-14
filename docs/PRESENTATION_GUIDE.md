# Football Analytics — short presentation guide

## 1. What the application does

We have two data flows: **historical La Liga statistics**, processed as a batch, and **fictional match events**, processed as they arrive. Both appear in Grafana dashboards.

## 2. Ingest the historical data

**`football/ingest.py`** reads StatsBomb JSON files containing fixtures, events and lineups. A Football-Data.co.uk CSV provides an independent result cross-check. Ingestion downloads missing files or reuses a verified local cache.

Original files go into **`data/raw/`**. **`data/manifest.json`** records their sources and fingerprints, while **`data/selection.json`** identifies the detailed matches selected for processing.

## 3. Validate and process it

**`football/audit.py`** checks the source structure, event counts and agreement between fixture results and the CSV.

**`football/batch.py`** uses **PySpark** to turn nested JSON into tables and calculate team points, goals, passes, shots, player statistics and cumulative match history. Python expresses the processing logic; Java runs Spark inside its container.

Season results cover all 380 fixtures. Detailed event/player statistics cover only the selected matches, so always mention the current sample coverage.

## 4. Save the historical results

Spark writes processed match and event tables as **Parquet** under **`data/curated/`**. Parquet is a typed, column-oriented format suited to analytical data.

The batch also uses **PyMongo** to save prepared team, player and history views in **MongoDB**. These indexed views support fast API queries. Once the views are ready, the historical overview points to the published dataset generation.

## 5. Generate and publish fictional events

The batch saves historical event probabilities in **`data/calibration.json`**. **`football/producer.py`** uses them to generate fictional passes, shots and fouls. These are simulated events, separate from the real season results.

**Pydantic** validates each event. The producer publishes its JSON to the **Kafka** topic **`football.synthetic.events.v1`**, using the simulation ID as the message key. Kafka keeps an ordered message log between the producer and Spark.

## 6. Process the stream

**`football/stream.py`** uses **Spark Structured Streaming** to read Kafka in small batches, with a five-second processing trigger.

The worker validates events and saves unique records in MongoDB. Exact duplicates do not increase totals; invalid or conflicting events go into quarantine. Spark recalculates the affected match's score and counters, writes its Parquet archive under **`data/synthetic/`**, then updates its Mongo summary.

A persistent checkpoint tracks stream progress. After interruption, retries rebuild derived results from the accepted events. The stores can briefly disagree while processing catches up.

## 7. Serve and display the results

**`football/api.py`** uses **FastAPI**, served by **Uvicorn**, to expose Mongo results as JSON. Dashboard requests read these stored views rather than running Spark again.

**Grafana**, through its **Infinity plugin**, calls the API and displays the values. The historical dashboard shows season/sample statistics; the synthetic dashboard refreshes every five seconds to show arriving events.

**Flow to remember:**

```text
Historical: Sources → Python ingestion → Spark batch → Parquet + MongoDB
Fictional:  Producer → Kafka → Spark Streaming → Parquet + MongoDB
Display:    MongoDB → FastAPI → Grafana
```

## 8. Start and demonstrate the app

**Docker Compose** runs the services together, supplies their dependencies and connects them. The host **`data/`** folder keeps files, while Docker volumes preserve MongoDB, Kafka, Grafana and stream checkpoints.

1. Open **Docker Desktop** and wait for its Linux engine.
2. Double-click **`run.cmd`**, then choose **1** to start/resume. Missing images trigger setup; missing historical results trigger a batch. Existing published data is reused.
3. Show the historical dashboard. Select **Real Madrid**: its season summary has **38 matches and 90 points**. Explain the detailed-event coverage separately.
4. Choose **2** in the launcher for a new fictional match. Select the printed **`live-...`** ID in Grafana after the first batch. Watch the counter reach **90 events**.
5. Open **`http://localhost:8000/docs`** to show the API response behind a dashboard.
6. Choose **4** to stop services. Stored data remains available for the next run.

Default Grafana address: **`http://localhost:3000`**. The launcher prints the actual URLs if ports differ. Choose **3: Setup / rebuild** after code changes. IntelliJ's **Football Analytics - Resume services** configuration can resume the stack after initial preparation.

**Closing explanation:** “Python brings in the data, Spark calculates the statistics, Kafka carries fictional live events, MongoDB and Parquet store the results, FastAPI serves them, and Grafana displays them.”
