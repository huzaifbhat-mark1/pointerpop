@echo off
title PointerPop Launcher
python --version >nul 2>&1
if errorlevel 1 goto :nopython
python "%~dp0pointerpop_app.py"
if errorlevel 1 pause
exit /b 0

:nopython
echo [ERROR] Python 3 is required. Download from https://www.python.org/downloads/ and check "Add Python to PATH".
pause
exit /b 1
