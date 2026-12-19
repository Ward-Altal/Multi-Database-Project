@echo off
cd /d "%~dp0"
echo Masar - local four-database demonstration
echo Allow a minute or two for the databases to start.
"LocalRuntime\python\python.exe" -u "Masar\windows.py"
if errorlevel 1 pause
