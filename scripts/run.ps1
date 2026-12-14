param(
    [ValidateSet('Start', 'Setup', 'Live', 'Stop', 'Status', 'Logs', 'Presentation')]
    [string]$Action = 'Start',
    [switch]$NoBrowser
)
. "$PSScriptRoot/common.ps1"

function Assert-Docker {
    if (!(Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker Desktop is required. Install it, start its Linux engine, then launch again.'
    }
    $engine = & docker info --format '{{.OSType}}'
    if ($LASTEXITCODE -ne 0) {
        throw 'Cannot reach Docker. Start Docker Desktop with the Linux engine and wait for it to be ready.'
    }
    if ($engine.Trim() -ne 'linux') { throw 'Switch Docker Desktop to Linux containers, then launch again.' }
    if (!(Test-Path .env)) { Copy-Item .env.example .env }
    Invoke-Compose --profile jobs config --quiet
}

function Open-FootballPages {
    $grafana = Get-LocalUrl grafana 3000
    $api = Get-LocalUrl api 8000
    Write-Host "Historical dashboard: $grafana/d/liga-history"
    Write-Host "Synthetic dashboard:  $grafana/d/fictional-match"
    Write-Host "API explorer:         $api/docs"
    if (!$NoBrowser) {
        Start-Process "$grafana/d/liga-history"
        Start-Process "$grafana/d/fictional-match"
    }
}

function Invoke-LauncherSetup {
    & "$PSScriptRoot/setup.ps1"
}

function Start-Football {
    # Compose builds missing images, but setup also prepares the cache and tests.
    $availableImages = @(& docker image ls --format '{{.Repository}}:{{.Tag}}')
    if ($LASTEXITCODE -ne 0) { throw 'Cannot list Docker images. Check Docker Desktop and try again.' }
    $missingImage = $false
    foreach ($image in 'football-app:d3', 'football-spark:d3', 'football-analytics-grafana') {
        if ($availableImages -notcontains $image) { $missingImage = $true }
    }
    if ($missingImage) {
        Write-Host 'First-time preparation: building images, preparing the cache and running tests.'
        Invoke-LauncherSetup
    }
    Write-Host 'Starting MongoDB, the API and Grafana. Waiting for health checks...'
    Invoke-Compose up -d --wait mongo api grafana
    $api = Get-LocalUrl api 8000
    # Network/HTTP failures stop startup. Only a successful empty response triggers loading.
    $history = Invoke-RestMethod "$api/api/historical/overview" -TimeoutSec 15
    if ($null -eq $history) {
        Write-Host 'No published history. Preparing historical data...'
        Invoke-Compose stop stream
        if (!(Test-Path data/selection.json)) {
            Invoke-Compose run --rm --no-deps jobs python -m football.fixture_cache
            Invoke-Compose run --rm jobs python -m football.ingest --offline --limit 3
        } else {
            Write-Host 'Reusing data/selection.json. Existing historical coverage is preserved.'
        }
        Invoke-Compose run --rm batch
        $history = Invoke-RestMethod "$api/api/historical/overview" -TimeoutSec 15
        if ($null -eq $history -or $history.events -lt 1) { throw 'Batch finished without publishing historical data.' }
    }
    Write-Host "Historical data: $($history.metadata_matches) fixtures, $($history.selected_matches) event-covered matches."
    Invoke-Compose up -d --wait kafka topic stream
    Write-Host 'Services started. The stream may need a little longer for its first Spark micro-batch.'
    Open-FootballPages
}

if ($Action -eq 'Presentation') {
    Start-Process (Join-Path (Split-Path $PSScriptRoot -Parent) 'docs/presentation/index.html')
    return
}
Assert-Docker
switch ($Action) {
    'Setup' { Invoke-LauncherSetup; Write-Host 'Setup passed. Choose Start next.' }
    'Start' { Start-Football }
    'Live' {
        Start-Football
        Write-Host 'Select the new live-* ID printed below in the Synthetic Match Monitor. Reload its selector after the first batch.'
        & "$PSScriptRoot/live_demo.ps1" -Seconds 90 -EventsPerSecond 1
    }
    'Stop' { & "$PSScriptRoot/stop.ps1"; Write-Host 'Services stopped. Stored data and checkpoints are retained.' }
    'Status' { Invoke-Compose ps -a }
    'Logs' { Invoke-Compose logs --tail 80 stream api grafana }
}
