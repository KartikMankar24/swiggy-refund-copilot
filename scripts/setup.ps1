$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot
try {
    if (-not (Test-Path ".venv")) {
        python -m venv .venv
    }
    & .\.venv\Scripts\python.exe -m pip install --upgrade pip
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    if (-not (Test-Path ".env")) {
        Copy-Item ".env.example" ".env"
    }
    Write-Host "Setup complete for $RepoRoot"
} finally {
    Pop-Location
}
