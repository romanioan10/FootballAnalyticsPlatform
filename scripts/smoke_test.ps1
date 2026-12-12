param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_-]{1,64}$')][string]$SimulationId,
    [ValidateRange(1,1800)][int]$Count = 90,
    [switch]$Replay,
    [ValidateRange(1,60)][int]$RequestTimeoutSec = 15
)
. "$PSScriptRoot/common.ps1"
$api = Get-LocalUrl api 8000
$grafana = Get-LocalUrl grafana 3000
function Wait-Summary([int]$Target) {
    $deadline = (Get-Date).AddSeconds(150)
    do {
        $summary = $null
        try { $summary = Invoke-RestMethod "$api/api/simulations/$SimulationId" -TimeoutSec $RequestTimeoutSec }
        catch { if ($_.Exception.Response.StatusCode.value__ -ne 404) { throw } }
        if ($summary.events -eq $Target) { return $summary }
        Start-Sleep 2
    } while ((Get-Date) -lt $deadline)
    throw "Timed out waiting for $Target unique events for $SimulationId"
}
if ((Invoke-RestMethod "$api/ready").status -ne 'ready') { throw 'API unavailable' }
if ((Invoke-RestMethod "$grafana/api/health").database -ne 'ok') { throw 'Grafana unavailable' }
foreach ($uid in 'liga-history','fictional-match') {
    $dashboard = (Invoke-RestMethod "$grafana/api/dashboards/uid/$uid").dashboard
    if (!$dashboard.panels) { throw "Missing $uid" }
}
$history = Invoke-RestMethod "$api/api/historical/overview"
if ($history.events -lt 1 -or $history.joins.matched -lt 1) { throw 'Missing historical pipeline results' }
$audit = Get-Content -Raw -Encoding UTF8 data/validation.json | ConvertFrom-Json
$team = Invoke-RestMethod "$api/api/historical/teams/$($audit.sample_team.team_id)"
if ($history.events -ne $audit.events -or $history.shots -ne $audit.shots -or
    $team.points -ne $audit.sample_team.points -or $team.matches_played -ne $audit.sample_team.matches_played) {
    throw 'Historical REST response disagrees with source audit'
}
$null = Wait-Summary $Count
if ($Replay) {
    if ($Count -ge 1800) { throw 'Replay needs room for one sentinel: use a seed-7 demo below 1800 events' }
    Invoke-Compose restart stream
    # Replay the entire prefix and append a sentinel. Seeing the sentinel proves the replay was consumed.
    $Count += 1
    Invoke-Compose run --rm producer --simulation-id $SimulationId --seed 7 --max-events $Count --interval 0
}
$summary = Wait-Summary $Count
& "$PSScriptRoot/verify_grafana.ps1" -SimulationId $SimulationId -ApiUrl $api -GrafanaUrl $grafana
$rows = @()
$after = 0
while ($rows.Count -lt $Count) {
    $page = Invoke-RestMethod "$api/api/simulations/$SimulationId/events?limit=500&after=$after"
    if (!$page) { break }
    if ($page[-1].sequence_no -le $after) { throw 'Event page cursor did not advance' }
    $rows += $page
    $after = $page[-1].sequence_no
}
if (@($rows.event_id | Sort-Object -Unique).Count -ne $Count -or $rows.Count -ne $Count) { throw 'Duplicate or missing event' }
$expected = @{
    home_score = @($rows | Where-Object { $_.outcome -eq 'goal' -and $_.team_id -eq $_.home_team_id }).Count
    away_score = @($rows | Where-Object { $_.outcome -eq 'goal' -and $_.team_id -eq $_.away_team_id }).Count
    shots = @($rows | Where-Object event_type -eq 'shot').Count
    pass_attempts = @($rows | Where-Object event_type -eq 'pass').Count
    completed_passes = @($rows | Where-Object outcome -eq 'completed').Count
    fouls = @($rows | Where-Object event_type -eq 'foul').Count
}
foreach ($metric in $expected.Keys) {
    if ($expected[$metric] -ne $summary.$metric) { throw "Incorrect $metric" }
}
# Read all three stores, including the archive that a REST-only smoke cannot validate.
Invoke-Compose run --rm batch python -m football.verify_simulation --simulation-id $SimulationId --expected-count $Count
Invoke-Compose run --rm --no-deps jobs python -m football.mongo_schema
$summary | ConvertTo-Json
