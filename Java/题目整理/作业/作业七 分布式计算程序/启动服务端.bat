@echo off
cd /d "%~dp0"
java -cp classes Server
if errorlevel 1 pause
