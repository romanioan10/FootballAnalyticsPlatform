$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

function Invoke-Compose {
    & docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose $args failed ($LASTEXITCODE)" }
}
function Get-LocalUrl($Service, $Port) {
    $address = Invoke-Compose port $Service $Port
    return "http://$($address.Trim())"
}
