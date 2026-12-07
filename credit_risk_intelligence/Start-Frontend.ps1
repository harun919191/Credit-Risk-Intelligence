param([switch]$Preview)
$ErrorActionPreference = 'Stop'
$f6Node = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe'
$f6Vite = Join-Path $PSScriptRoot 'frontend\node_modules\vite\bin\vite.js'
if (-not (Test-Path -LiteralPath $f6Vite)) { throw 'Install the pinned frontend dependencies first; see README.md.' }
Push-Location -LiteralPath (Join-Path $PSScriptRoot 'frontend')
try {
    if ($Preview) { & $f6Node $f6Vite preview --host 127.0.0.1 --port 5173 --strictPort }
    else { & $f6Node $f6Vite --config (Join-Path $PSScriptRoot 'frontend\vite.config.ts') --host 127.0.0.1 --port 5173 --strictPort }
} finally { Pop-Location }
