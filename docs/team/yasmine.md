# Yasmine — Grafana dashboards and REST integration

## Player selection and readability follow-up, 2026-12-12

Implemented at Gabi's request on `feature/dashboard-player-ux`; agent execution does not claim Yasmine's personal review. Version 6 has 16 historical and nine synthetic panels. The searchable player dropdown depends on the selected team and shows real names with stable IDs. It defaults to Choose a player, disables custom values, and shows No processed players for this team when the API returns none. The detail table shows shots, attempted/completed passes and completion percentage; zero attempts produce an unavailable percentage, not zero. Both selector and detail use the existing bounded player-list API. No API/event contract, data, batch or stream code changed.

Four single-value KPI cards replace the cramped combined stat panel, with 42 px values and exact units. Tables retain declared ordering with a 70 px minimum column width. The coverage banner has more height and shorter scope/empty-state instructions. Player statistics remain sample-wide and independent of the history cutoff; team rankings remain visible.

Validation: Node syntax, dashboard static checks and existing PowerShell verifier unit checks passed. The final live verifier exited 0 (`data/player_ux_grafana_final.log`): **23 data-panel targets and five query variables** matched REST, including two players, another covered team, unobserved team, stale/wrong/empty player IDs, and the previous history/synthetic edge cases. Temporary inline Infinity queries tested missing names and zero-attempt percentages with controlled inputs; those rows were never written to API/Mongo or saved dashboards. The previous 83-test backend suite was not rerun for this dashboard-only change.

Actual Chrome checks at 1536×816: searching Modri selected Luka Modrić (#5463), showing three shots, 127 attempts, 120 completions and 94.5%; searching 5574 selected Toni Kroos, showing zero shots, 120 attempts, 111 completions and 92.5%. Switching to Barcelona cleared the selected player, displayed the no-processed-players message and removed the detail row. All four KPI values (380, 1043, 3, 9687), the full form row and the complete coverage text were readable. A restored narrow Chrome window also displayed the whole banner and readable stacked KPI cards. Joint student review, a truly empty installation and fresh-machine reproduction remain open.

## Petri integration follow-up, 2026-12-12

At Gabi's request, the Petri acceptance work ran the previously pending live verifier. It found nested row-array wrappers yielding empty frames for valid selected teams/simulations. The generator now uses `$append(..., [])` to preserve zero/one/many rows. Version 4 also retains exact counts/IDs instead of short-unit rounding, with percentage overrides preserved; static guards cover both corrections. All 16 live data-panel targets and four variable queries matched REST, including another team and empty/missing simulation selections, on the pinned Infinity 4.1.8 runtime. The actual Chrome count increased 90 → 180 → 300 without manual reload. This updates runtime evidence, not the historical record of Yasmine's original session below. [Petri's note](petri.md) records exact limits and remaining joint UX findings. Yasmine's personal review/sign-off is still pending.

Branch: `feature/grafana`. Verification date: 2026-12-09. FastAPI remains the only serving API. No API contracts, processing jobs or frontend application were changed.

## Status and observed evidence

Implemented two committed provisioned dashboards, a deterministic dashboard generator, explicit datasource/provider settings and a panel-to-REST comparison script. **Live acceptance is pending.** This session could not reach a Docker engine, FastAPI or Grafana; no rendered-panel, installed-plugin or Kafka/Spark refresh success is claimed.

| Command actually run | Observed result |
|---|---|
| `git branch --show-current` | `feature/grafana`; initial worktree clean. |
| `node scripts/build_dashboards.cjs` | Generated both committed JSON files. Node is needed only for editing/regeneration, not startup. |
| `node --check scripts/build_dashboards.cjs` | Passed syntax validation. |
| `powershell -NoProfile -ExecutionPolicy Bypass -File tests/verify_grafana_unit.ps1` | Passed query substitution/frame decoding and rejection of wrong records, wrong counters, missing frames, parser errors and null-to-zero conversion. These are local unit checks with in-memory responses, not live service evidence. |
| `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify_grafana.ps1 -StaticOnly` | `STATIC OK: liga-history, 9 panels, 1 variables` and `STATIC OK: fictional-match, 9 panels, 3 variables`. Checks query host/parser/columns, variable bindings, datasource IDs and panel bounds/overlaps. Does not execute JSONata or render Grafana. |
| `docker compose config --quiet` | Exit 0; warning that the user Docker config could not be read. |
| `docker compose ps -a` | Failed: default Docker named pipe does not exist. |
| `docker -H npipe:////./pipe/dockerDesktopLinuxEngine version` | Client 29.1.3 available; Linux engine pipe does not exist. |
| `Start-Process -FilePath 'C:/Program Files/Docker/Docker/Docker Desktop.exe' -WindowStyle Hidden` | Launch attempted; subsequent engine checks still failed. `docker desktop status` also reported inability to retrieve status and a Docker log-directory access error. |
| `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify_grafana.ps1 -SimulationId grafana-d3-verification -ApiUrl http://localhost:8000 -GrafanaUrl http://localhost:3000` | Static checks passed, then `/ready` failed to connect. The ID is a probe, not a created/verified simulation. |
| `git diff --check` | Passed. |

The existing local `data/validation.json` records 380 metadata fixtures, 380 exact CSV joins, 3 event fixtures, 9,687 events, 76 shots, 2,984 passes and 2,265 completions. Its Real Madrid reference is team 220, 38 played, 28/6/4 W/D/L and 90 points; match 3825739 is Real Madrid 5–1 Sporting Gijón. These are **cached baseline references**, not new HTTP/Grafana observations. The live verifier requires the matching historical example and compares every queried panel cell with the current API.

## Provisioning, permissions and parser

- Image: [`docker/Grafana.Dockerfile`](../../docker/Grafana.Dockerfile), Grafana **11.6.11**, Infinity **4.1.8**, installed at build time in `/opt/infinity`, outside the persistent `/var/lib/grafana` volume. Runtime UID is 472; `chmod -R a+rX` preserves backend executability and permits directory traversal/read access. No unsigned-plugin override. Installation/signature loading still need runtime confirmation.
- [Infinity 4.1.8's declared Grafana dependency](https://github.com/grafana/grafana-infinity-datasource/blob/v4.1.8/src/plugin.json) includes 11.6.11. Compatible pins by declaration are not proof of installation.
- Datasource: [`api.yml`](../../docker/grafana/provisioning/datasources/api.yml), UID `football-rest`, type `yesoreyeram-infinity-datasource`, proxy access, default/noneditable, version 2. Both base URL and `allowedHosts` use **`http://api:8000`**. Host localhost is for the user's browser only.
- Provider: [`provider.yml`](../../docker/grafana/provisioning/dashboards/provider.yml), folder **Football Analytics**, path `/opt/dashboards`, polling every 10 seconds, UI edits disabled. Compose mounts the provider and committed JSON read-only; startup needs no panel building or Node installation.
- Queries use `json`, `url`, `table`, `parser=backend` (JSONata) and explicit typed columns. Root-level REST arrays have an empty selector. Filtered results are array-wrapped, including empty selections. The overview's object becomes one row; `null` becomes an empty array. No assumed `data`/`items` envelope. See [Infinity JSONata parser](https://grafana.com/docs/plugins/yesoreyeram-infinity-datasource/latest/query/backend/) and [template variable conventions](https://grafana.com/docs/plugins/yesoreyeram-infinity-datasource/latest/variables/template-variables/).
- Counts use zero decimals; completion uses Grafana `percent` (0–100), one decimal. Null cells say **Not available**. Actual observed zeros remain zero. Percentage charts exclude zero-attempt teams; shot charts exclude unobserved teams. Ranking ties use team ID.
- REST rows populate every data panel and variable. No endpoint addition is needed. Simulation summaries expose participant IDs and combined totals. Two hidden dependent variables resolve participant IDs; name panels look them up in the historical team list. Before historical batch publication names are unavailable; the selected-record table retains participant IDs.

## Reproducible textual panel inventory

Regenerate JSON with `node scripts/build_dashboards.cjs`. Inspect the committed inventory without Node:

```powershell
foreach ($file in Get-ChildItem docker/grafana/dashboards/*.json) {
    $dash = Get-Content -Raw -Encoding UTF8 $file.FullName | ConvertFrom-Json
    $dash.title
    $dash.panels | Select-Object id, title, type, gridPos
}
```

Historical: [`historical.json`](../../docker/grafana/dashboards/historical.json), UID `liga-history`, title **Historical La Liga 2015/16**. Variable `team_id` shows names (`__text`) and sends IDs (`__value`), default Real Madrid/220. It filters IDs 4, 5, 8 and 9; league panels stay global. Points ties are not official head-to-head rankings.

| ID | Panel/type | REST source and scope | Grid x/y/w/h |
|---|---|---|---|
| 1 | Sources and coverage / text | Credits, sample warning, missing-data and filter instructions | 0/0/24/4 |
| 2 | Season and sample KPIs / stat | `/api/historical/overview`: season fixtures/goals; sample fixture/event counts | 0/4/24/4 |
| 3 | Season results / table | `/api/historical/teams?limit=500`: team, played, W/D/L, GF/GA/GD, points | 0/8/24/10 |
| 4 | Selected team: season results / table | Same list filtered by selected team ID | 0/18/12/5 |
| 5 | Selected team: sample coverage / table | Covered matches, shots, attempted/completed passes, completion % | 12/18/12/5 |
| 6 | Top teams by shots / horizontal bar | Same list, observed teams only, descending shots, first 10 | 0/23/12/9 |
| 7 | Top teams by completion / horizontal bar | Same list, positive attempts only, descending %, first 10 | 12/23/12/9 |
| 8 | Selected team: completed passers / table | `/api/historical/players?team_id=${team_id}&sort=completed_passes&limit=10` | 0/32/12/9 |
| 9 | Selected team: shooters / table | Same player route, `sort=shots`; IDs retained when names absent | 12/32/12/9 |

Synthetic: [`synthetic.json`](../../docker/grafana/dashboards/synthetic.json), UID `fictional-match`, title **Synthetic Match Monitor**, refresh **5s**. Visible `simulation_id` comes from `/api/metadata`; hidden `home_team_id` / `away_team_id` depend on it. New IDs appear on page reload; panel refresh is not claimed to refresh selector options automatically. Every data panel is titled SYNTHETIC.

| ID | Panel/type | REST source and scope | Grid x/y/w/h |
|---|---|---|---|
| 1 | SYNTHETIC / SIMULATED banner / text | Empty-state instructions, refresh and combined-total limitations | 0/0/24/4 |
| 2 | Home team / table | Historical teams filtered by selected simulation's home ID | 0/4/6/5 |
| 3 | Home goals / away goals / stat | Selected simulation list row | 6/4/12/5 |
| 4 | Away team / table | Historical teams filtered by away ID | 18/4/6/5 |
| 5 | Match minute / stat | Maximum accepted simulated minute, 0–90 | 0/9/8/4 |
| 6 | Processed events / stat | Deduplicated published event count | 8/9/8/4 |
| 7 | Shots and fouls / stat | Combined totals for both sides | 16/9/8/4 |
| 8 | Passes / stat | Completed and attempted totals, both sides | 0/13/12/5 |
| 9 | Selected record and IDs / table | Simulation ID, home/away IDs, minute | 12/13/12/5 |

Simulation values use `/api/simulations?simulation_id=${simulation_id}` and also filter the returned array to that exact ID. An absent/empty selector yields no rows, not all matches or a detail-route 404. The banner remains visible before any simulation exists; unavailable numeric values are never presented as a fabricated 0–0 match. No cumulative trend is inferred from cursor-paginated events.

## Quick demonstration and pending live verification

Start Docker Desktop with a working Linux engine first. Commands below are **pending in this session**. Keep existing volumes/checkpoints. Follow README setup/ingestion/batch steps if images or historical views are absent.

```powershell
docker compose build grafana
docker compose up -d api grafana stream
docker compose exec grafana id
docker compose exec grafana grafana cli --pluginsDir /opt/infinity plugins ls
docker compose exec grafana ls -l /opt/infinity/yesoreyeram-infinity-datasource
docker compose exec grafana wget -qO- http://api:8000/ready
docker compose exec grafana wget -qO- http://api:8000/api/historical/teams/220
docker compose logs --tail 100 grafana api stream
```

Expect UID 472, Infinity 4.1.8, a readable plugin manifest/executable backend, ready API and team 220's 90 points. For loading failures inspect the first signature/version/permission error in Grafana logs; do not enable unsigned plugins as a workaround. A healthy Grafana `/api/health` alone does not establish datasource connectivity. Investigate DNS errors on the Compose network; a browser reaching localhost does not establish container connectivity.

1. Open [Historical La Liga 2015/16](http://localhost:3000/d/liga-history). Select Real Madrid. Check 38 played, 28 wins, 6 draws, 4 losses, 90 points, and season vs event coverage. Switch to a team without covered event fixtures: season results remain present, event cells say Not available, player panels have no rows. Inspect chart labels and percentage units.
2. Open [Synthetic Match Monitor](http://localhost:3000/d/fictional-match) before publication. Confirm empty panels and instructions. Start a paced producer in a second terminal with a **fresh** ID:

   ```powershell
   docker compose run --rm producer --simulation-id grafana-demo-unique --seed 7 --max-events 90 --interval 0.6
   ```

3. After Spark's first batch, reload and select that ID. Compare names/IDs and score with [the selected simulation JSON](http://localhost:8000/api/simulations/grafana-demo-unique). Watch the event count on successive 5-second refreshes. The API minute is a match clock, not wall-clock elapsed time.
4. Once publication settles, verify the **same ID**:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify_grafana.ps1 -SimulationId grafana-demo-unique
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/smoke_test.ps1 -SimulationId grafana-demo-unique -Count 90
   ```

   The verifier checks plugin/datasource health, retrieves provisioned dashboards, executes all **16 data-panel targets and four variable queries** through `/api/ds/query`, and compares frame values/nulls with REST. It exercises another team filter and missing/empty simulation selection, failing on HTTP/parser/schema/value/filter errors. The smoke script additionally checks event-derived score/pass/shot/foul totals. No direct fixture insertion substitutes for Kafka/Spark.

5. Run the verifier with `-ObserveRefresh` while the same paced simulation is publishing (prefer a longer run for its 90-second observation window). It polls the event panel every 5 seconds and requires an increase bounded by the subsequent REST count. Snapshot comparisons allow one Spark publication between REST and panel reads; rapid continuous updates may require retry. This proves repeated Infinity queries, **not the browser timer**. The browser check remains separate. Supply `-ApiUrl` / `-GrafanaUrl` for custom addresses; otherwise the verifier discovers Compose's published ports.

## Remaining acceptance checks and limits

- Build/start the image; confirm installed plugin version/signature, UID/executable access, datasource health and Grafana-to-FastAPI networking.
- Run the live verifier on the historical reference and an actual Kafka → Spark → Mongo simulation; retain its output. Check JSONata roots with Infinity 4.1.8, including zero/one/many rows.
- Inspect the UI at presentation resolution: readable names/nulls/percentages, selectors updating dependent panels, navigation links working. Observe at least two browser refreshes with increasing processed-event counts.
- Check new IDs after reload and a clean empty database state. Missing-ID queries are not a full fresh-install test. Capture screenshots/Query Inspector output after these checks; this note supplies the permitted textual inventory meanwhile.
- Recreate Grafana with persisted storage and confirm updated file provisioning. The plugin path avoids volume shadowing by design; recreation was not executed here.

Team/player event comparisons reflect unequal sample coverage. Player absence is not zero performance. Simulation selectors are capped at 500 IDs; names require historical batch data. Summary totals combine both teams and provide no possession, per-side pass/shot/foul counts or historical trend. Five-second polling displays published state, not measured processing latency or producer liveness. After production stops, the last summary remains visible without a reliable inactivity timestamp.
