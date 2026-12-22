param(
    [switch]$Mock,
    [switch]$Reset,
    [ValidateSet("", "demo", "loopback", "mic", "both")]
    [string]$Mode = ""
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$pythonExe = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$streamlitExe = Join-Path $PSScriptRoot ".venv\Scripts\streamlit.exe"

if (-not (Test-Path $pythonExe)) {
    Write-Error "Virtual environment not found at $pythonExe. Run python -m venv .venv and pip install -r requirements.txt first."
}

if (-not (Test-Path (Join-Path $PSScriptRoot ".env"))) {
    Copy-Item (Join-Path $PSScriptRoot ".env.example") (Join-Path $PSScriptRoot ".env")
    Write-Host "Created .env from .env.example" -ForegroundColor Yellow
}

$logDir = Join-Path $PSScriptRoot "storage\data"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$backendOutLog = Join-Path $logDir "backend.log"
$backendErrLog = Join-Path $logDir "backend.err.log"

$backendArgs = @("-u", "-m", "backend.main")
if ($Mock) { $backendArgs += "--mock" }
if ($Reset) { $backendArgs += "--reset" }
if ($Mode) { $backendArgs += @("--mode", $Mode) }

Write-Host "Starting Meeting Analyzer parallel backend..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $pythonExe `
    -ArgumentList $backendArgs `
    -WorkingDirectory $PSScriptRoot `
    -RedirectStandardOutput $backendOutLog `
    -RedirectStandardError $backendErrLog `
    -WindowStyle Hidden `
    -PassThru

Write-Host "Backend PID: $($backendProc.Id) (logs: storage/data/backend.log)" -ForegroundColor DarkGray
Write-Host "Starting Streamlit frontend on http://localhost:8501 ..." -ForegroundColor Cyan

$env:PYTHONPATH = $PSScriptRoot
try {
    & $streamlitExe run "frontend/app.py" --server.headless true --browser.gatherUsageStats false
}
finally {
    if ($backendProc -and -not $backendProc.HasExited) {
        Write-Host "Stopping backend process ($($backendProc.Id))..." -ForegroundColor Yellow
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
