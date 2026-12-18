# Check the configured local NexaMart connector after the servers are running.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$agent = Join-Path $root 'EngagePilot-AI\agent-service'
$pythonPath = Join-Path $agent '.venv\Scripts\python.exe'
if (-not (Test-Path $pythonPath)) { throw 'First run SETUP_WINDOWS.ps1' }
Push-Location $agent
try {
    & $pythonPath -m scripts.verify_nexamart
    if ($LASTEXITCODE -ne 0) { throw 'Connection verification failed. Check Django and FastAPI console logs.' }
}
finally { Pop-Location }
