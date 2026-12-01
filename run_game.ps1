<#
.SYNOPSIS
    Installs the game's dependencies and starts Forest of Life.

.DESCRIPTION
    Runs `uv sync` in this folder and then `uv run main.py`.

    Double-clicking a .ps1 file usually opens it in an editor instead of running
    it, so use the matching run_game.cmd for a double-click launcher, or run it
    from a shell:

        powershell -NoProfile -ExecutionPolicy Bypass -File .\run_game.ps1

.NOTES
    Close the game window to stop the script.
#>

[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

# Always work from the folder this script lives in, wherever it was started from.
Set-Location -LiteralPath $PSScriptRoot

function Stop-WithError {
    param([string] $Message, [int] $Code)

    Write-Host ''
    Write-Host $Message -ForegroundColor Red
    Write-Host ''
    # When launched by double-click the window would otherwise vanish before the
    # reason for the failure can be read.
    if ($Host.Name -eq 'ConsoleHost') {
        Read-Host 'Press Enter to close this window' | Out-Null
    }
    exit $Code
}

$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) {
    Stop-WithError 'uv was not found on PATH. Install it from https://docs.astral.sh/uv/ and try again.' 1
}

Write-Host 'Checking dependencies (uv sync)...' -ForegroundColor Green
& $uv.Source sync
if ($LASTEXITCODE -ne 0) {
    Stop-WithError "uv sync failed with exit code $LASTEXITCODE." $LASTEXITCODE
}

Write-Host 'Starting Forest of Life - close the game window to stop.' -ForegroundColor Green
& $uv.Source run main.py
$code = $LASTEXITCODE
if ($code -ne 0) {
    Stop-WithError "The game stopped with exit code $code." $code
}
