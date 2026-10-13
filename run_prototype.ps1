# Bima Sahayak - start the interactive prototype.
#
#   .\run_prototype.ps1
#
# Activates the project environment if it is there, then serves the prototype
# on http://127.0.0.1:8000 and opens a browser.

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (Test-Path ".\activate.ps1") {
    . .\activate.ps1
} else {
    Write-Host "activate.ps1 not found - using whatever 'python' is on PATH." -ForegroundColor Yellow
}

# pydantic is the only hard requirement for the engine itself.
python -c "import pydantic" 2>$null
if (-not $?) {
    Write-Host "Installing the engine's one dependency (pydantic)..." -ForegroundColor Cyan
    python -m pip install --quiet "pydantic>=2.9"
}

$port = if ($args.Count -gt 0) { $args[0] } else { "8000" }
python prototype\app.py $port
