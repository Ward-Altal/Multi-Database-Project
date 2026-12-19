@echo off
echo Three nodes will start. Node 3 will stop before a second read.
call "%~dp0Start Live.cmd" --cluster --check --outage-test
pause
