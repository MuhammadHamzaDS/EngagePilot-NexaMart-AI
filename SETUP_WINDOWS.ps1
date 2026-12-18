# EngagePilot + NexaMart local developer setup (Windows PowerShell)
# Run from the folder holding EngagePilot-AI and ecommerce-web.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$agent = Join-Path $root 'EngagePilot-AI\agent-service'
$backend = Join-Path $root 'ecommerce-web\backend'
$frontend = Join-Path $root 'ecommerce-web\frontend'
$dashboard = Join-Path $root 'EngagePilot-AI\owner-dashboard'
if (-not (Test-Path (Join-Path $agent '.env'))) {
    throw 'agent-service/.env is missing. Copy your existing private .env from the old project, or create one from .env.example and fill DATABASE_URL, CREDENTIAL_ENCRYPTION_KEY, JWT_SECRET_KEY.'
}
if (-not (Test-Path (Join-Path $backend '.env'))) {
    throw 'ecommerce-web/backend/.env is missing. Copy your existing private .env from the old project, or create one from .env.example and fill Django database/SECRET_KEY settings.'
}
function PythonInVenv($directory) {
    $pythonPath = Join-Path $directory '.venv\Scripts\python.exe'
    if (-not (Test-Path $pythonPath)) {
        Write-Host "Creating .venv in $directory..."
        Push-Location $directory
        try { python -m venv .venv; if ($LASTEXITCODE -ne 0) { throw 'Could not create Python venv.' } }
        finally { Pop-Location }
    }
    return $pythonPath
}
$agentPython = PythonInVenv $agent
$djangoPython = PythonInVenv $backend
Write-Host 'Installing EngagePilot Python packages...'
& $agentPython -m pip install -r (Join-Path $agent 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'EngagePilot dependency installation failed.' }
Write-Host 'Installing Django Python packages...'
& $djangoPython -m pip install -r (Join-Path $backend 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'NexaMart dependency installation failed.' }
Write-Host 'Applying database migrations (existing data is not deleted)...'
Push-Location $agent
try { & $agentPython -m alembic upgrade head; if ($LASTEXITCODE -ne 0) { throw 'FastAPI migrations failed.' } }
finally { Pop-Location }
Push-Location $backend
try { & $djangoPython manage.py migrate; if ($LASTEXITCODE -ne 0) { throw 'Django migrations failed.' } }
finally { Pop-Location }
Write-Host 'Installing storefront dependencies...'
Push-Location $frontend
try { npm ci --no-audit --no-fund; if ($LASTEXITCODE -ne 0) { throw 'Storefront npm ci failed.' } }
finally { Pop-Location }
Write-Host 'Installing dashboard dependencies...'
Push-Location $dashboard
try { npm ci --no-audit --no-fund; if ($LASTEXITCODE -ne 0) { throw 'Dashboard npm ci failed.' } }
finally { Pop-Location }
Write-Host 'Now connect the EXISTING NexaMart organization. Password stays hidden.'
Push-Location $agent
try { & $agentPython -m scripts.setup_nexamart --skip-verify; if ($LASTEXITCODE -ne 0) { throw 'NexaMart connector setup failed.' } }
finally { Pop-Location }
Write-Host 'Setup complete. Run .\RUN_WINDOWS.cmd and then .\CHECK_CONNECTION_WINDOWS.ps1.'
