# Uses a separate venv and Django-created TEST DB only. No production migrations.
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$root=$PSScriptRoot
if (!$env:DB_USER -or !$env:DB_PASSWORD) { throw 'Set DB_USER and DB_PASSWORD locally for a dedicated PostgreSQL test role with CREATEDB. See PROFESSIONAL_GUIDE.md.' }
if (!$env:DB_HOST) { $env:DB_HOST='127.0.0.1' }
if (!$env:DB_PORT) { $env:DB_PORT='5432' }
$env:DB_NAME='nexamart_agent_ci'
$env:DEBUG='False'
$env:NEXAMART_AGENT_TEST_ROOT=$root
if (!(Test-Path '.integration-venv\Scripts\python.exe')) { py -3.13 -m venv .integration-venv; if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 venv failed' } }
$python=Join-Path $root '.integration-venv\Scripts\python.exe'
$backend=Join-Path $root 'reference_store\ecommerce-web\backend'
& $python -m pip install -r (Join-Path $root 'requirements.txt') -r (Join-Path $backend 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed, no database tests run' }
$env:SECRET_KEY=(& $python -c 'import secrets; print(secrets.token_urlsafe(48))')
Push-Location $backend
try {
    & $python manage.py check
    if ($LASTEXITCODE -ne 0) { throw 'Django check failed' }
    & $python manage.py test apps.engagepilot_integration --verbosity 2 --noinput
    if ($LASTEXITCODE -ne 0) { throw 'Real database release tests failed' }
    Write-Host 'PostgreSQL integration gate passed. Meta delivery still requires live test phone.'
} finally { Pop-Location; Remove-Item Env:SECRET_KEY -ErrorAction SilentlyContinue }
