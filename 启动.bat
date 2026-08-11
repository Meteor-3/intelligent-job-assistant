@echo off
cd /d "%~dp0"

start "Backend" /D "%~dp0backend" cmd /k python start_backend.py
start "Frontend" /D "%~dp0frontend" cmd /k npm run dev

exit
