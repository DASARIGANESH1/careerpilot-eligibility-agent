# PowerShell test script for CareerPilot Eligibility Agent (Windows).
# Runs the test suite with coverage. Exits nonzero on failure.
#   PS> .\scripts\test.ps1
#
# Manual equivalent:
#   .\.venv\Scripts\Activate.ps1
#   pytest tests/ --cov=app --cov-report=term-missing

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

$pythonExe = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    Write-Error "Virtual environment not found. Run .\scripts\setup.ps1 first."
    exit 1
}

Write-Host "Running ruff lint ..." -ForegroundColor Cyan
& $pythonExe -m ruff check app tests
if ($LASTEXITCODE -ne 0) {
    Write-Error "Ruff lint failed."
    exit 1
}

Write-Host ""
Write-Host "Running pytest with coverage ..." -ForegroundColor Cyan
& $pythonExe -m pytest tests/ --cov=app --cov-report=term-missing
if ($LASTEXITCODE -ne 0) {
    Write-Error "Tests failed."
    exit 1
}

Write-Host ""
Write-Host "All checks passed." -ForegroundColor Green
