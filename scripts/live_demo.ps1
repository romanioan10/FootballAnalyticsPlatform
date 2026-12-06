param(
    [ValidatePattern('^[a-zA-Z0-9_-]{1,64}$')]
    [string]$SimulationId = ("live-" + [guid]::NewGuid().ToString("N").Substring(0,8)),
    [ValidateRange(60,120)][int]$Seconds = 90,
    [ValidateRange(1,5)][int]$EventsPerSecond = 1
)
. "$PSScriptRoot/common.ps1"
$count = $Seconds * $EventsPerSecond
$interval = (1.0 / $EventsPerSecond).ToString([Globalization.CultureInfo]::InvariantCulture)
Invoke-Compose up -d --wait stream api
$api = Get-LocalUrl api 8000
$existing = Invoke-RestMethod "$api/api/simulations?simulation_id=$SimulationId" -TimeoutSec 5
if ($existing.Count -gt 0) { throw "Simulation $SimulationId already exists. Choose a fresh ID for this live check." }
Write-Host "Publishing $count events for $SimulationId at up to $EventsPerSecond per second."
Invoke-Compose run --rm producer --simulation-id $SimulationId --seed 7 --max-events $count --interval $interval
$deadline = (Get-Date).AddSeconds(120)
do {
    try {
        $summary = Invoke-RestMethod "$api/api/simulations/$SimulationId" -TimeoutSec 5
        if ($summary.events -eq $count) {
            $summary | ConvertTo-Json
            return
        }
    } catch {
        if ($_.Exception.Response.StatusCode.value__ -ne 404) { throw }
    }
    Start-Sleep -Seconds 2
} while ((Get-Date) -lt $deadline)
throw "Spark summary for $SimulationId did not reach $count events. Inspect docker compose logs stream."
