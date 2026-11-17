param([switch]$Dev)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Run setup.ps1 first.' }
if (-not (Test-Path -LiteralPath '.env')) { throw 'Create .env from .env.example and configure DATABASE_URL.' }
$pgData = Join-Path $PSScriptRoot 'data\postgres'
$pgBin = Get-ChildItem 'C:\Program Files\PostgreSQL' -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1
if ($pgBin -and (Test-Path -LiteralPath $pgData)) {
    $pgCtl = Join-Path $pgBin.FullName 'bin\pg_ctl.exe'
    & $pgCtl -D $pgData status *> $null
    if ($LASTEXITCODE -ne 0) {
        $log = Join-Path $PSScriptRoot 'work\postgres.log'
        $arguments = @('-D', ('"' + $pgData + '"'), '-l', ('"' + $log + '"'), '-o', '"-p 55432 -h 127.0.0.1"', 'start')
        $starter = Start-Process -FilePath $pgCtl -ArgumentList $arguments -WindowStyle Hidden -PassThru
        if (-not $starter.WaitForExit(60000)) { throw 'PostgreSQL startup timed out. See work\postgres.log.' }
        if ($starter.ExitCode -ne 0) { throw 'PostgreSQL startup failed. See work\postgres.log.' }
    }
}
& $python -m alembic -c backend\alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed. Check DATABASE_URL and PostgreSQL.' }
if ($Dev) {
    Write-Host 'Run npm.cmd run dev in frontend in a second terminal. API: http://127.0.0.1:8000'
    & $python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
} else {
    if (-not (Test-Path -LiteralPath 'frontend\dist\index.html')) {
        Push-Location frontend
        try { npm.cmd run build; if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' } } finally { Pop-Location }
    }
    Write-Host 'Audit is available at http://127.0.0.1:8000. Press Ctrl+C to stop.'
    & $python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
}
