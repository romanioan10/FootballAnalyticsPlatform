# Seven-and-a-half-minute D3 walkthrough

This is a presentation plan, not a claim that a human timed the walkthrough. Build images, run setup, publish historical batch results and warm the stream before class. Keep `quality_report.md`, `batch_report.json`, the API and both dashboards open. Use the README's process-scoped launcher if direct PowerShell execution is disabled. Plan 5–8 minutes once services are warm; image pulls and cold Spark startup are outside that window.

| Time | Presenter | Show and explain |
| --- | --- | --- |
| 0:00–0:45 | Petri | Open `REQUIREMENTS_TRACEABILITY.md`: implemented layers, current functions, preliminary analytics and progress against D2. Point to one connected pipeline. |
| 0:45–1:30 | Maria | Show raw provenance, the nine verified checksums and quality report. Compare 380 fixture results with only three detailed event files. Inspect match 3825739, Real Madrid 5–1 Sporting Gijón, in original JSON and both CSV score columns. |
| 1:30–2:35 | Gabi | Show typed Parquet and the historical dashboard: Real Madrid has 38 played, 90 points, 110/34 goals. Set Through date to `2016-01-17`, window 5: form `WWDWW`, 13 points, 25/6 goals; inspect the cumulative chart and match history. API `/matches` and `/form` provide the same data. Fixture history is complete but detailed event totals are sampled. |
| 2:35–4:45 | Roman, Tudor, Yasmine | Run the paced producer below under a fresh ID. Show Kafka offsets and stream log, then reload/select that ID in Grafana. Observe two processed-event increases on automatic refresh and compare the selected REST record. Explain goal-as-shot, participant IDs/names and sample-based probabilities. |
| 4:45–6:45 | Tudor, Petri | Show the completed pre-class replay/persistence acceptance JSON and checkpoint. A prefix plus one sentinel gives 91 unique events. Explain exact REST/Mongo/Parquet payload and counter checks; transport offsets can exceed 91 after replay. Start another replay only if the measured machine latency fits the slot; otherwise identify the displayed result as rehearsal evidence. |
| 6:45–7:30 | All six | Name remaining checks: joint UX review, second machine, full event coverage/resource limits, final report/slides and six-member confirmation. Each member explains the input/output of their own layer and one adjacent layer. |

## Commands prepared before the clock

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1
docker compose run --rm jobs python -m football.ingest --offline --limit 3
docker compose run --rm batch
docker compose run --rm jobs python -m football.quality --compare-mongo
docker compose up -d --wait api grafana stream
# Rehearse once under an unused ID before class; preserve the resulting evidence.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/rehearse.ps1 -Replay -CheckPersistence
```

## Live segment commands

```powershell
$demoId = 'class-' + [guid]::NewGuid().ToString('N').Substring(0,8)
$demoId # Keep this exact value for selector, API and replay.
docker compose run --rm producer --simulation-id $demoId --seed 7 --max-events 90 --interval 0.6
# Optional extended live check; run before class if restart/verification exceeds the slot.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/smoke_test.ps1 -SimulationId $demoId -Count 90 -Replay
```

Open `http://localhost:3000/d/liga-history`, `http://localhost:3000/d/fictional-match` and `http://localhost:8000/docs` using configured ports. Select the same ID in every comparison; reload to discover a newly created ID. Do not start a second producer on that ID. Do not replay after changing the generator or calibration.

If the publisher is unavailable, use the verified offline cache and identify the mirror. If Docker is unavailable, show the raw source report as a partial demonstration; do not claim a live Kafka/Grafana result. If a cold worker exceeds the live slot, show its actual lag/logs and separately label any earlier rehearsal evidence. Browser auto-refresh, new-machine reproduction, joint student review and the administrative team-size decision are separate observations, never inferred from passing unit tests.
