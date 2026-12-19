@echo off
cd /d "%~dp0"
"LocalRuntime\python\python.exe" -u "Masar\app.py" --rehearse --open --port 8788
if errorlevel 1 pause
