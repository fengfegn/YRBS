param(
    [switch]$NoBrowser
)

$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
$npm = (Get-Command npm.cmd -ErrorAction Stop).Source
$logs = Join-Path $projectRoot "logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null

$backendLog = Join-Path $logs "flask.log"
$frontendLog = Join-Path $logs "vite.log"
Start-Process -FilePath $python -ArgumentList "backend\app.py" -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput $backendLog -RedirectStandardError (Join-Path $logs "flask-error.log")
Start-Process -FilePath $npm -ArgumentList "run", "dev", "--", "--port", "5173" -WorkingDirectory (Join-Path $projectRoot "frontend") -WindowStyle Hidden -RedirectStandardOutput $frontendLog -RedirectStandardError (Join-Path $logs "vite-error.log")

$healthUrl = "http://127.0.0.1:5000/api/health"
for ($attempt = 1; $attempt -le 15; $attempt++) {
    try {
        $health = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
        if ($health.status -eq "ok") { break }
    } catch {
        Start-Sleep -Seconds 1
    }
}

if ($health.status -ne "ok") {
    throw "Flask did not become ready. Check $backendLog."
}

$url = "http://127.0.0.1:5173"
Write-Host "YRBS analysis platform: $url"
if (-not $NoBrowser) { Start-Process $url }
