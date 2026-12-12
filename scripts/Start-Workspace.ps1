$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot
Set-Location -LiteralPath $project
if (!$env:DATABASE_URL) { . "$PSScriptRoot/Start-LocalPostgres.ps1" }
if (!(Test-Path '.venv/Scripts/python.exe')) {
    python -m venv .venv
    & ./.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
    if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
}
if (!(Test-Path 'frontend/dist/index.html')) {
    Push-Location frontend
    try {
        npm.cmd ci
        if ($LASTEXITCODE) { throw 'Frontend installation failed.' }
        npm.cmd run build
        if ($LASTEXITCODE) { throw 'Frontend build failed.' }
    } finally { Pop-Location }
}
if (!$env:RELAY_REQUESTER_TOKEN) { $env:RELAY_DEMO_MODE = '1' }
& ./.venv/Scripts/python.exe -m uvicorn workspace_api:app --app-dir backend --host 127.0.0.1 --port 8000

