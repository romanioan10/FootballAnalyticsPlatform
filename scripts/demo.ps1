param([switch]$Offline, [string]$SimulationId = ("demo-" + [guid]::NewGuid().ToString("N").Substring(0,8)),
    [ValidateRange(1,380)][int]$HistoricalMatches = 3)
. "$PSScriptRoot/common.ps1"
$ingestArgs = @('run','--rm','jobs','python','-m','football.ingest','--limit',[string]$HistoricalMatches)
if ($Offline) { $ingestArgs += '--offline' }
Invoke-Compose @ingestArgs
Invoke-Compose run --rm batch
& "$PSScriptRoot/start.ps1"
Write-Host "Open Synthetic Match Monitor. Select $SimulationId after the first micro-batch."
Invoke-Compose run --rm producer --simulation-id $SimulationId --seed 7 --max-events 90 --interval 0.6
& "$PSScriptRoot/smoke_test.ps1" -SimulationId $SimulationId -Count 90
