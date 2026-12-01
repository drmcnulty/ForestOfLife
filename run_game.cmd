@echo off
rem Double-click launcher for Forest of Life: runs run_game.ps1 from this folder.
rem (Double-clicking a .ps1 normally opens it in an editor, so this .cmd is the
rem file to double-click.)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_game.ps1"
