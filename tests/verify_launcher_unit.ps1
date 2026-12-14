# Controlled tests of the actual launcher functions. No Docker services are touched.
$ErrorActionPreference = 'Stop'
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $PSScriptRoot '../scripts/run.ps1'), [ref]$null, [ref]$errors)
if ($errors) { throw $errors[0] }
$ast.FindAll({param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst]}, $true) |
    ForEach-Object { Invoke-Expression $_.Extent.Text }

$NoBrowser = $true
$script:calls = [Collections.Generic.List[string]]::new()
$script:selection = $false
$script:reply = 'existing'
$script:reads = 0
$script:images = @('football-app:d3', 'football-spark:d3', 'football-analytics-grafana')
$script:setupFails = $false
function docker {
    $script:calls.Add('docker ' + ($args -join ' '))
    $global:LASTEXITCODE = 0
    $script:images
}
function Invoke-LauncherSetup {
    $script:calls.Add('setup')
    if ($script:setupFails) { throw 'Setup tests failed' }
}
function Invoke-Compose { $script:calls.Add($args -join ' ') }
function Get-LocalUrl($Service, $Port) { "http://127.0.0.1:$Port" }
function Start-Process { throw 'Browser should remain closed with -NoBrowser' }
function Test-Path($Path) {
    if ($Path -ne 'data/selection.json') { throw "Unexpected path: $Path" }
    return $script:selection
}
function Invoke-RestMethod {
    param($Uri, $TimeoutSec)
    $script:reads++
    if ($script:reply -eq 'error') { throw 'API connection failed' }
    if ($script:reply -eq 'empty' -and $script:reads -eq 1) { return $null }
    return @{metadata_matches=380; selected_matches=20; events=50000}
}
function Assert($Condition, $Message) { if (!$Condition) { throw $Message } }
function Reset-Scenario($Reply, $Selection) {
    $script:calls.Clear(); $script:reads = 0; $script:reply = $Reply; $script:selection = $Selection
}

Reset-Scenario existing $false
Start-Football
Assert ($script:calls -notcontains 'run --rm batch') 'Start reprocessed existing history'
Assert (!($script:calls | Where-Object { $_ -match 'football.ingest|football.fixture_cache' })) 'Start changed an existing snapshot'
Assert ($script:calls -contains 'up -d --wait kafka topic stream') 'Streaming services were not started'

Reset-Scenario empty $false
Start-Football
Assert ($script:calls -contains 'run --rm jobs python -m football.ingest --offline --limit 3') 'Empty system did not select the quick sample'
Assert ($script:calls -contains 'run --rm --no-deps jobs python -m football.fixture_cache') 'Empty system did not prepare the cache'
Assert ($script:calls.IndexOf('stop stream') -lt $script:calls.IndexOf('run --rm batch')) 'Stream must stop before batch'
Assert ($script:calls.IndexOf('run --rm batch') -lt $script:calls.IndexOf('up -d --wait kafka topic stream')) 'Stream started before batch finished'

Reset-Scenario empty $true
Start-Football
Assert ($script:calls -contains 'run --rm batch') 'Existing selection was not processed for empty history'
Assert (!($script:calls | Where-Object { $_ -match 'football.ingest|football.fixture_cache' })) 'Existing historical selection was replaced'

Reset-Scenario error $false
$failed = $false
try { Start-Football } catch { $failed = $_.Exception.Message -match 'API connection failed' }
Assert $failed 'API failure was hidden'
Assert ($script:calls -notcontains 'run --rm batch') 'API failure triggered historical overwriting'
Assert ($script:calls -notcontains 'up -d --wait kafka topic stream') 'Startup continued after API failure'

Reset-Scenario existing $false
$script:images = @()
Start-Football
Assert ($script:calls -contains 'setup') 'Missing images did not trigger setup'
Assert ($script:calls.IndexOf('setup') -lt $script:calls.IndexOf('up -d --wait mongo api grafana')) 'Services started before setup completed'

Reset-Scenario existing $false
$script:setupFails = $true
$failed = $false
try { Start-Football } catch { $failed = $_.Exception.Message -match 'Setup tests failed' }
Assert $failed 'Setup failure was hidden'
Assert ($script:calls -notcontains 'up -d --wait mongo api grafana') 'Services started after failed setup'

Reset-Scenario existing $false
function docker { $global:LASTEXITCODE = 1 }
$failed = $false
try { Start-Football } catch { $failed = $_.Exception.Message -match 'Cannot list Docker images' }
Assert $failed 'Docker image-list failure was hidden'
Assert ($script:calls.Count -eq 0) 'Services started after Docker listing failed'
Write-Output 'LAUNCHER OK: history preserved; empty initialization ordered; selection preserved; missing images trigger setup; failures stop startup; browser suppressed'
