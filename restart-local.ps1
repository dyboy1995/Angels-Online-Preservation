$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$serverPorts = @(16768, 16769, 21238, 2121, 8280)

# Reinicio = stop-local.ps1 + espera de puertos + start-local.ps1.
# No borra cuentas, personajes ni configuracion: solo mata el proceso del
# servidor (como el script de cierre) y lo vuelve a levantar con los datos
# ya guardados en SQLite.
Write-Output 'Restarting the local server.'
Write-Output 'Return to character selection first: unsaved in-game progress is lost.'
Write-Output ''

$script:LASTEXITCODE = 0
Write-Output '--- stopping ---'
& (Join-Path $PSScriptRoot 'stop-local.ps1')
if ($LASTEXITCODE -ne 0) {
    throw "stop-local.ps1 failed (exit $LASTEXITCODE)."
}

# stop-local.ps1 ya espera a que mueran los procesos; esto cubre el caso de
# que el sistema tarde un instante en soltar los puertos.
$busy = @()
$deadline = (Get-Date).AddSeconds(20)
while ((Get-Date) -lt $deadline) {
    $busy = @($serverPorts | Where-Object {
        Get-NetTCPConnection -State Listen -LocalPort $_ -ErrorAction SilentlyContinue
    })
    if ($busy.Count -eq 0) { break }
    Start-Sleep -Milliseconds 300
}
if ($busy.Count -gt 0) {
    throw "Ports still in use after stopping: $($busy -join ', ')."
}
Start-Sleep -Milliseconds 500

Write-Output ''
Write-Output '--- starting ---'
$script:LASTEXITCODE = 0
& (Join-Path $PSScriptRoot 'start-local.ps1')
if ($LASTEXITCODE -ne 0) {
    throw "start-local.ps1 failed (exit $LASTEXITCODE)."
}

Write-Output ''
Write-Output 'Restart complete. Login: 127.0.0.1:16768'
