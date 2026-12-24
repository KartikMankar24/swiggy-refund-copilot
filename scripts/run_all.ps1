$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot
try {
    & .\.venv\Scripts\python.exe -m pytest
    & .\.venv\Scripts\python.exe -m eval.run_eval --config D
} finally {
    Pop-Location
}
