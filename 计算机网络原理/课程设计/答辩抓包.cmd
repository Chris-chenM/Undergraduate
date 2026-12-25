@echo off
setlocal
"D:\anaconda3\python.exe" -X utf8 -u "%~dpn0.py"
set "result=%errorlevel%"
pause
exit /b %result%
