@echo off
cd /d "%~dp0"
title NeuroSavjetnik
where python >nul 2>nul
if errorlevel 1 (
  echo Python nije instaliran. Instalirajte Python 3.10+ sa python.org i oznacite "Add to PATH".
  pause
  exit /b 1
)
if not exist .venv (
  echo Prvo pokretanje: pripremam okruzenje, sacekajte...
  python -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
)
.venv\Scripts\python run.py
if errorlevel 1 pause
