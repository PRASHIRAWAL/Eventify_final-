param(
    [int]$Port = 8000
)
$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $projectRoot ".local-backup\v4\clean\Scripts\python.exe"
$database = Join-Path $projectRoot ".local-backup\v4\eventify-demo-v4.db"
if (-not (Test-Path -LiteralPath $database)) {
    throw "Demo database not found. Run scripts/provision_demo.py first."
}
if (-not (Test-Path -LiteralPath $python)) {
    throw "Python 3.13 environment not found at $python."
}
$env:EVENTIFY_DB_URL = "sqlite:///" + $database.Replace("\", "/")
Set-Location -LiteralPath $projectRoot
& $python -m uvicorn backend.main:app --host 127.0.0.1 --port $Port --no-access-log
