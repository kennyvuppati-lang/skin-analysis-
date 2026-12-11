# Starts the service with the demonstration page for a LOCAL demonstration.
#
#   Usage:   .\run-demo.ps1
#   Then open http://127.0.0.1:8000/demo in a browser. Press Ctrl+C to stop.
#
# Authentication is disabled here, so the server listens on 127.0.0.1 only and is
# not reachable from other computers. Never use these settings on a shared server.
# Use test photographs only; do not upload photographs of patients.

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Write-Host 'Creating the virtual environment (first run only)...'
    python -m venv .venv
    & $python -m pip install --quiet --disable-pip-version-check -r requirements.txt
}

$env:ANALYSIS_AUTH_DISABLED = 'true'
$env:ANALYSIS_DEMO_UI = 'true'

Write-Host ''
Write-Host 'Demonstration page: http://127.0.0.1:8000/demo' -ForegroundColor Green
Write-Host 'Press Ctrl+C to stop.'
Write-Host ''
& $python -m flask --app wsgi run --host 127.0.0.1 --port 8000
