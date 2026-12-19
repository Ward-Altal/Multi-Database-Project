@echo off
cd /d "%~dp0"
echo Masar - three local Cassandra nodes. Allow several minutes to start.
"LocalRuntime\python\python.exe" -u "Masar\windows.py" --cluster
if errorlevel 1 pause
