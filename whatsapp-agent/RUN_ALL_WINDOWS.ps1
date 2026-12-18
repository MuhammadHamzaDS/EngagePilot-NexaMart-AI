$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
& .\.venv\Scripts\python.exe -m scripts.verify_live --store-only
if ($LASTEXITCODE -ne 0) { throw 'Store preflight failed. Fix configuration before launching.' }
# New terminal windows, no changes to NexaMart or PostgreSQL.
Start-Process cmd.exe -ArgumentList '/k','RUN_WEBHOOK.cmd' -WorkingDirectory $PSScriptRoot
Start-Process cmd.exe -ArgumentList '/k','RUN_WORKER.cmd' -WorkingDirectory $PSScriptRoot
Start-Process cmd.exe -ArgumentList '/k','RUN_MONITOR.cmd' -WorkingDirectory $PSScriptRoot
Start-Process 'http://127.0.0.1:8003'
