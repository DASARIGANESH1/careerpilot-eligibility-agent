# PowerShell setup script for CareerPilot Eligibility Agent (Windows).
# Does not require administrator permissions and does not change system-wide
# execution policy. Run from a normal user PowerShell session:
#
#   PS> .\scripts\setup.ps1
#
# Manual equivalent (see README.md):
#   py -3.11 -m venv .venv
#   .\.venv\Scripts\Activate.ps1
#   python -m pip install --upgrade pip
#   pip install -r requirements.txt
#   pip install -r requirements-dev.txt

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

Write-Host "CareerPilot Eligibility Agent - setup" -ForegroundColor Cyan
Write-Host "Project root: $projectRoot"

# --- 1. Python version check ---
$pyVersion = & python --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "Python is not installed or not on PATH. Install Python 3.11 or 3.12 first."
    exit 1
}
Write-Host "Detected: $pyVersion"

# --- 2. Virtual environment ---
$venvPath = Join-Path $projectRoot ".venv"
if (-not (Test-Path $venvPath)) {
    Write-Host "Creating virtual environment at $venvPath ..."
    & python -m venv $venvPath
    if ($LASTEXITCODE -ne 0) { Write-Error "Failed to create virtual environment."; exit 1 }
}

$pythonExe = Join-Path $venvPath "Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    Write-Error "Virtual environment python executable not found at $pythonExe"
    exit 1
}

# --- 3. Upgrade pip ---
Write-Host "Upgrading pip ..."
& $pythonExe -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Write-Error "pip upgrade failed."; exit 1 }

# --- 4. Install runtime dependencies ---
Write-Host "Installing runtime dependencies ..."
& $pythonExe -m pip install -r (Join-Path $projectRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { Write-Error "Runtime dependency installation failed."; exit 1 }

# --- 5. Install dev dependencies ---
Write-Host "Installing development dependencies ..."
& $pythonExe -m pip install -r (Join-Path $projectRoot "requirements-dev.txt")
if ($LASTEXITCODE -ne 0) { Write-Error "Dev dependency installation failed."; exit 1 }

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Activate the environment with:  .\.venv\Scripts\Activate.ps1"
Write-Host "Run the API with:               .\scripts\start.ps1"
Write-Host "Run tests with:                 .\scripts\test.ps1"
