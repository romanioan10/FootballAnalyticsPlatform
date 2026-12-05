# Six-minute D3 walkthrough

Build images, run pytest and rehearse the quick demo before class. Use an unused simulation ID. Keep the validation report, two dashboards and one PowerShell terminal open.

| Time | Show and explain |
|---|---|
| 0:00–0:50 | Open data/manifest.json and fixtures/README.md. Identify original StatsBomb JSON, season CSV, checksums and the publisher/mirror distinction. |
| 0:50–1:45 | Run the audit command from the README. Compare event coverage of three fixtures to season coverage of 380. Open raw match 3825739 and the Real Madrid 5–1 result. |
| 1:45–2:40 | Open the curated matches/events directories and /api/historical/teams/220. Verify 38 played and 90 points against the audit. Show the historical team's event coverage and top-player panels. |
| 2:40–4:20 | With stream already running, start the README producer under a new ID. Show Kafka offsets, stream logs, REST summary and the 5-second monitor. Observe two different event counts. Explain the goal-as-shot rule. |
| 4:20–5:35 | Run smoke_test with -Replay on the seed-7, 90-event match. Inspect 91 distinct event IDs, summary and archive; explain why the replay adds one event. Allow extra startup time for Spark. |
| 5:35–6:00 | Use D3_PROGRESS.md to distinguish checks observed today from pending integration and D4 validation. Each member explains the input and output of their layer. |

If Docker is unavailable, the source audit is a valid partial demonstration. Identify the missing live evidence explicitly. Never present an offline source count as a streaming result.
