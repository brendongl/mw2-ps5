@echo off
rem MW2 for PS5 builder: opens the builder's window in your browser.
rem Double-click this file, or drag your disc image onto it. Nothing is installed.
setlocal EnableExtensions
title MW2 for PS5 builder
set "HERE=%~dp0"
set "HERE=%HERE:~0,-1%"
set "PY=%HERE%\app\tools\python\python.exe"
if not exist "%PY%" (
    echo The builder's tools are missing.
    echo Unpack the whole zip first ^(right-click, Extract All^), then run this file from the unpacked folder.
    echo.
    pause
    exit /b 1
)
cd /d "%HERE%"
"%PY%" -u "%HERE%\app\source\builder\app.py" %*
if errorlevel 1 (
    echo.
    echo The builder stopped. app\work\build.log has the details.
    pause
)
