param(
    [ValidatePattern('^[a-zA-Z0-9_-]{1,64}$')]
    [string]$SimulationId = ('petri-' + [guid]::NewGuid().ToString('N').Substring(0,8)),
    [ValidateRange(1,1799)][int]$Count = 90,
    [switch]$Replay,
    [switch]$CheckPersistence
)
. "$PSScriptRoot/common.ps1"
$clock = [Diagnostics.Stopwatch]::StartNew()
Invoke-Compose up -d --wait api grafana stream
$api = Get-LocalUrl api 8000
$existing = Invoke-RestMethod "$api/api/simulations?simulation_id=$SimulationId" -TimeoutSec 15
if ($existing.Count -gt 0) { throw 'Choose a fresh simulation ID; rehearsal never resets existing records.' }
Write-Host "Rehearsing $SimulationId through Kafka and Spark; reload Grafana and select this ID."
Invoke-Compose run --rm producer --simulation-id $SimulationId --seed 7 --max-events $Count --interval 0.6
& "$PSScriptRoot/smoke_test.ps1" -SimulationId $SimulationId -Count $Count -Replay:$Replay
$expected = $Count
if ($Replay) { $expected++ }
if ($CheckPersistence) {
    $before = Invoke-RestMethod "$api/api/simulations/$SimulationId" -TimeoutSec 15 | ConvertTo-Json -Compress
    Invoke-Compose stop stream api grafana mongo kafka
    Invoke-Compose up -d --wait api grafana stream
    & "$PSScriptRoot/smoke_test.ps1" -SimulationId $SimulationId -Count $expected
    $after = Invoke-RestMethod "$api/api/simulations/$SimulationId" -TimeoutSec 15 | ConvertTo-Json -Compress
    if ($before -cne $after) { throw 'Simulation summary changed across stop/start' }
}
$clock.Stop()
$result = @{status='pass'; simulation_id=$SimulationId; expected_events=$expected;
    replay_checked=[bool]$Replay; persistence_checked=[bool]$CheckPersistence;
    elapsed_seconds=[math]::Round($clock.Elapsed.TotalSeconds,2); browser_refresh='requires separate UI observation'}
New-Item -ItemType Directory -Force data/acceptance | Out-Null
$result | ConvertTo-Json | Set-Content -Encoding UTF8 "data/acceptance/rehearsal-$SimulationId.json"
$result | ConvertTo-Json
