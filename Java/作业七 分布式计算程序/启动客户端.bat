@echo off
cd /d "%~dp0"
java -cp classes Client
if errorlevel 1 pause
