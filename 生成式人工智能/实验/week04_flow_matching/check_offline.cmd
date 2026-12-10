@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -Command "Get-ChildItem outputs/offline/run-*.log,outputs/offline/error-*.log | Sort-Object LastWriteTime -Descending | Select-Object -First 2 | ForEach-Object { $_.Name; Get-Content -LiteralPath $_.FullName -Tail 12 }"
pause
