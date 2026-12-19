@echo off
call "%~dp0Start Live.cmd" --cluster
if errorlevel 1 pause
