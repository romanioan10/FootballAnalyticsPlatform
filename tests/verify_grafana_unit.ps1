# Local verifier unit checks only; these do not establish Grafana/API integration.
$ErrorActionPreference = 'Stop'
$source = Join-Path $PSScriptRoot '../scripts/verify_grafana.ps1'
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($source, [ref]$null, [ref]$parseErrors)
if ($parseErrors) { throw $parseErrors[0] }
$helpers = 'Assert', 'Expand-Query', 'Query-Infinity', 'Compare-Rows'
foreach ($function in $ast.FindAll({ param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst]
}, $true) | Where-Object { $_.Name -in $helpers }) {
    Invoke-Expression $function.Extent.Text
}
function Must-Fail([scriptblock]$Action) {
    $failed = $false
    try { & $Action } catch { $failed = $true }
    if (!$failed) { throw 'Verifier accepted a deliberately incorrect value' }
}
$plugin = 'yesoreyeram-infinity-datasource'
$GrafanaUrl = 'http://unused.invalid'
$query = [pscustomobject]@{
    refId = 'A'; url = 'http://api:8000/api/simulations?simulation_id=${simulation_id}'
    root_selector = "`$append(`$[simulation_id = '`${simulation_id}'], [])"
    columns = @([pscustomobject]@{ selector = 'simulation_id'; text = 'Simulation'; type = 'string' },
        [pscustomobject]@{ selector = 'shots'; text = 'Shots'; type = 'number' })
}
$vars = @{ simulation_id = 'local-unit' }
$expanded = Expand-Query $query $vars
Assert ($expanded.url -eq 'http://api:8000/api/simulations?simulation_id=local-unit') 'Variable URL replacement failed'
Assert ($expanded.root_selector -eq "`$append(`$[simulation_id = 'local-unit'], [])") 'JSONata variable replacement failed'
Must-Fail { Expand-Query $query @{} }

# Simulate Grafana's columnar frame shape, including a real null and a real zero.
# No listener, fake API service or database is created.
$script:reply = '{"results":{"A":{"frames":[{"schema":{"fields":[{"name":"Simulation"},{"name":"Shots"}]},"data":{"values":[["local-unit","other-unit"],[0,null]]}}]}}}' | ConvertFrom-Json
function Invoke-RestMethod { param($Uri, $Method, $ContentType, $Body) return $script:reply }
$actual = @(Query-Infinity $query $vars)
$expected = @([pscustomobject]@{ simulation_id = 'local-unit'; shots = 0 },
    [pscustomobject]@{ simulation_id = 'other-unit'; shots = $null })
Compare-Rows $actual $expected $query.columns 'unit frame'
Must-Fail { Compare-Rows $actual @($expected[1], $expected[0]) $query.columns 'swapped record' }
$expected[0].shots = 1
Must-Fail { Compare-Rows $actual $expected $query.columns 'wrong counter' }
$expected[0].shots = 0
$expected[1].shots = 0
Must-Fail { Compare-Rows $actual $expected $query.columns 'missing converted to zero' }
Must-Fail { Compare-Rows @() @($expected[0]) $query.columns 'missing frame' }
$script:reply = '{"results":{"A":{"frames":[{"schema":{"fields":[{"name":"Simulation"}]},"data":{"values":[[]]}}]}}}' | ConvertFrom-Json
Assert (@(Query-Infinity $query $vars).Count -eq 0) 'Empty frame did not stay empty'
$script:reply = '{"results":{"A":{"error":"parser failed"}}}' | ConvertFrom-Json
Must-Fail { Query-Infinity $query $vars }
$dateColumn = @([pscustomobject]@{ selector='date'; text='Date'; type='timestamp' })
$epoch = ([DateTimeOffset]::Parse('2016-01-17T00:00:00Z')).ToUnixTimeMilliseconds()
Compare-Rows @(@{Date=$epoch}) @([pscustomobject]@{date='2016-01-17'}) $dateColumn 'UTC history date'
Must-Fail { Compare-Rows @(@{Date=($epoch + 3600000)}) @([pscustomobject]@{date='2016-01-17'}) $dateColumn 'wrong history timestamp' }
Write-Output 'UNIT OK: query substitution; frame decoding; null/zero distinction; wrong record/count/missing frame/parser rejection'
