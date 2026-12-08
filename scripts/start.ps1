# PowerShell start script for CareerPilot Eligibility Agent (Windows).
#   PS> .\scripts\start.ps1
#
# Manual equivalent:
#   .\.venv\Scripts\Activate.ps1
#   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

$pythonExe = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    Write-Error "Virtual environment not found. Run .\scripts\setup.ps1 first."
    exit 1
}

Write-Host "Starting CareerPilot Eligibility Agent ..." -ForegroundColor Cyan
Write-Host "  API:     http://127.0.0.1:8000"
Write-Host "  Swagger: http://127.0.0.1:8000/docs"
Write-Host "  Health:  http://127.0.0.1:8000/health"
Write-Host ""
Write-Host "Press Ctrl+C to stop." -ForegroundColor DarkGray
Write-Host ""

& $pythonExe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
