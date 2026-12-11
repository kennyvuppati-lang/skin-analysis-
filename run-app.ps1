# Starts the whole application for a LOCAL demonstration:
#   1. the Python analysis service on http://127.0.0.1:8000 (in a second window)
#   2. the Angular application on http://127.0.0.1:4200 (in this window)
#
#   Usage:   .\run-app.ps1
#   Then open http://127.0.0.1:4200 in a browser. Press Ctrl+C here, and close the
#   second window, to stop.
#
# Authentication is disabled for the local service, and both servers listen on
# 127.0.0.1 only, so nothing is reachable from other computers.
# Use test photographs only; do not upload photographs of patients.

$ErrorActionPreference = 'Stop'

$serviceScript = Join-Path $PSScriptRoot 'analysis-service\run-demo.ps1'
$frontendFolder = Join-Path $PSScriptRoot 'frontend-angular'

Start-Process powershell -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', "`"$serviceScript`""

Set-Location $frontendFolder
if (-not (Test-Path 'node_modules')) {
    Write-Host 'Installing frontend packages (first run only)...'
    npm install
}

Write-Host ''
Write-Host 'Application: http://127.0.0.1:4200' -ForegroundColor Green
Write-Host ''
npx ng serve --host 127.0.0.1 --port 4200
