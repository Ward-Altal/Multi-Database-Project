@echo off
cd /d "%~dp0"
echo Keep the regular demo stopped for this automatic test.
echo Three local nodes will start. Node 3 will stop before a second read.
"LocalRuntime\python\python.exe" -u "Masar\windows.py" --cluster --check --outage-test
pause
