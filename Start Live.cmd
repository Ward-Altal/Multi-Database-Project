@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
title Masar - Palestine heritage tourism
echo.
echo    MASAR  /  Local Windows demo
echo.
if not exist "Masar\windows.py" goto missing
if not exist "Masar\windows-lock.json" goto missing
if /I "%PROCESSOR_ARCHITECTURE%"=="AMD64" goto supported
if /I "%PROCESSOR_ARCHITEW6432%"=="AMD64" goto supported
echo This demo needs 64-bit x86 Windows.
goto failed
:supported
if exist "LocalRuntime\python\python.exe" goto ready
echo First setup needs internet. Downloads are stored only in LocalRuntime.
echo [1/3] Downloading and checking portable Python...
if not exist "%SystemRoot%\System32\curl.exe" goto nocurl
if not exist "LocalRuntime" mkdir "LocalRuntime"
if not exist "LocalRuntime" goto failed
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command ^
 "$ErrorActionPreference='Stop'; $item=(Get-Content -Raw -LiteralPath 'Masar\windows-lock.json' | ConvertFrom-Json).archives.python;" ^
 "$dir=Join-Path (Get-Location).Path 'LocalRuntime'; $zip=Join-Path $dir 'python-embed.zip'; $stage=Join-Path $dir ('python-stage-'+[guid]::NewGuid().ToString('N'));" ^
 "& ($env:SystemRoot+'\System32\curl.exe') -fSL --proto '=https' --retry 3 --connect-timeout 30 -o $zip $item.url; if ($LASTEXITCODE -ne 0) { throw 'Python download failed. Check access to www.python.org.' };" ^
 "$digest=[Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($zip)); if ([BitConverter]::ToString($digest).Replace('-','') -ne $item.sha256) { throw 'Python download did not pass SHA-256 verification.' };" ^
 "Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory($zip,$stage);" ^
 "[IO.File]::WriteAllLines((Join-Path $stage 'python312._pth'),[string[]]@('python312.zip','.','Lib/site-packages','../../Masar','import site'),[Text.Encoding]::ASCII);" ^
 "[IO.Directory]::Move($stage,(Join-Path $dir 'python')); [IO.File]::Delete($zip)"
if errorlevel 1 goto failed
:ready
if /i "%~1"=="--rehearse" goto rehearse
"LocalRuntime\python\python.exe" -B -u "Masar\setup_windows.py"
if errorlevel 1 goto failed
echo [3/3] Starting the live databases and loading sample data...
echo Keep this window open. The first start can take a few minutes.
"LocalRuntime\python\python.exe" -B -u "Masar\windows.py" %*
if errorlevel 1 goto failed
exit /b 0
:rehearse
"LocalRuntime\python\python.exe" -B -u "Masar\app.py" --rehearse --open --port 8788
if errorlevel 1 goto failed
exit /b 0
:missing
echo Please extract the entire GitHub ZIP before running Start Live.cmd.
goto failed
:nocurl
echo Windows curl.exe is missing. Use up-to-date Windows 10 or 11 x64.
:failed
echo.
echo Masar could not start. Read the error above and run Start Live.cmd again.
echo Try a short, writable folder such as C:\Masar. Logs are in LocalRuntime\state.
if "%~1"=="" pause
exit /b 1
