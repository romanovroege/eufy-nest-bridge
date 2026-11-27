$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
}
function Require-Tool($name, $id) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw "Install $id manually; winget is unavailable." }
        & winget.exe install --id $id --exact --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity
        if ($LASTEXITCODE -ne 0) { throw "winget failed for $id ($LASTEXITCODE)" }
        Refresh-Path
    }
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "$name not found after installation. Restart Windows and rerun setup." }
}
try {
    Refresh-Path
    Require-Tool 'py.exe' 'Python.Python.3.12'
    Require-Tool 'node.exe' 'OpenJS.NodeJS.LTS'
    Require-Tool 'ffmpeg.exe' 'Gyan.FFmpeg'
    & py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python venv failed' }
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Python dependencies failed' }
    & npm.cmd install --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Node dependencies failed' }
    & .\.venv\Scripts\python.exe go2rtc_setup.py
    if ($LASTEXITCODE -ne 0) { Write-Warning 'go2rtc installation failed; repair from dashboard or use HLS.' }
    Write-Host 'Installation complete.'
    exit 0
} catch { Write-Host $_ -ForegroundColor Red; Read-Host 'Press Enter'; exit 1 }
