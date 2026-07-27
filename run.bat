@echo off
title AirPlay Receiver - iPhone to Windows Screen Mirroring
echo ========================================================
echo Starting AirPlay Receiver Server ^& Web Dashboard...
echo ========================================================

cd /d "%~dp0backend"

echo Checking Python dependencies...
python -m pip install setuptools --quiet
python -m pip install -r requirements.txt

echo.
echo Launching AirPlay Receiver Server...
start "" "http://localhost:3000"
python server.py

pause

