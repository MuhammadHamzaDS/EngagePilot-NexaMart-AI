$ErrorActionPreference = 'Stop'

Write-Host 'EngagePilot Owner Dashboard cleanup' -ForegroundColor Cyan
Write-Host 'Removing obsolete Teams / Approvals files...'

$obsolete = @(
  'src\pages\TeamPage.tsx',
  'src\pages\ApprovalsPage.tsx',
  'src\services\approvalService.ts',
  'src\types\approvals.ts'
)

foreach ($path in $obsolete) {
  if (Test-Path $path) {
    Remove-Item $path -Force
    Write-Host "Removed: $path" -ForegroundColor Yellow
  }
}

Write-Host 'Verifying new Owner Dashboard routes...' -ForegroundColor Cyan
$router = Get-Content 'src\router.tsx' -Raw
$sidebar = Get-Content 'src\components\layout\Sidebar.tsx' -Raw

if ($router -notmatch '/agent-chat') {
  throw 'Agent Chat route is missing. Make sure the corrected ZIP was extracted directly into the owner-dashboard project root.'
}
if ($router -match '/approvals' -or $router -match '/team') {
  throw 'Old Approvals/Team routes are still present in src/router.tsx.'
}
if ($sidebar -match 'Approvals' -or $sidebar -match 'Team') {
  throw 'Old Approvals/Team sidebar items are still present.'
}

Write-Host 'Source verification: PASS' -ForegroundColor Green
Write-Host 'Now run: npm run build' -ForegroundColor Green
Write-Host 'Then run: npm run dev' -ForegroundColor Green
