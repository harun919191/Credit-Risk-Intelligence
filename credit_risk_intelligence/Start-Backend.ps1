param([switch]$Persistence)
$ErrorActionPreference = 'Stop'
$f6Python = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
if (-not (Test-Path -LiteralPath $f6Python)) { throw 'Bundled Python not found. See README.md for the verified runtime.' }
Push-Location -LiteralPath (Join-Path $PSScriptRoot 'backend')
$priorEnabled=$env:FYP_STORAGE_ENABLED
$priorDatabase=$env:FYP_STORAGE_DATABASE
try {
    $env:FYP_STORAGE_ENABLED= $(if ($Persistence) { '1' } else { '0' })
    $env:FYP_STORAGE_DATABASE='m31882_academic_m3'
    Write-Host $(if ($Persistence) { 'Optional local PostgreSQL enabled; every save still requires explicit assessment opt-in.' } else { 'Persistence disabled; assessments remain available with saved=false.' })
    if ($Persistence) { & $f6Python -B (Join-Path $PSScriptRoot 'runtime_server.py') --database m31882_academic_m3 }
    else { & $f6Python -B .\app.py }
} finally { $env:FYP_STORAGE_ENABLED=$priorEnabled; $env:FYP_STORAGE_DATABASE=$priorDatabase; Pop-Location }
