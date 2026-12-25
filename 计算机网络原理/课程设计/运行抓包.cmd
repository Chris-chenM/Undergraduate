@echo off
setlocal
chcp 65001 >nul
set "PYTHONPATH=%~dp0.tools"
"D:\anaconda3\python.exe" -X utf8 "%~dp0提交材料\302025315345计算机科学与技术03网络编程源代码\ip_capture.py" WLAN
pause
