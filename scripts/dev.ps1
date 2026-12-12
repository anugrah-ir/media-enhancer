# Start FastAPI backend and Next.js frontend concurrently on Windows
$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"

$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    $VenvPython = "python"
}

Write-Host "Checking dependencies..." -ForegroundColor Cyan
& $VenvPython (Join-Path $PSScriptRoot "check-deps.py")

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -WorkingDirectory $BackendDir `
    -PassThru -NoNewWindow

Write-Host "Starting Next.js frontend on http://localhost:3000 ..." -ForegroundColor Green
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory $FrontendDir `
    -PassThru -NoNewWindow

try {
    Wait-Process -Id $BackendProc.Id, $FrontendProc.Id
} finally {
    if (-not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force }
    if (-not $FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force }
}
