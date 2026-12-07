param([ValidateSet('start','stop','status')][string]$Action='status')
$ErrorActionPreference='Stop'
$m5Python=Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $m5Python -B (Join-Path $PSScriptRoot 'database\cluster.py') $Action
if ($LASTEXITCODE -ne 0) { throw 'Existing project-local database action failed. No initialization or reinstallation is performed by M5A.' }
