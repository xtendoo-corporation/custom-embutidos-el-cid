@echo off
REM Arranca el puente de la bascula en Windows. Editar SCALE_SERIAL_PORT en .env (p. ej. COM3).
cd /d "%~dp0.."
if not exist venv\Scripts\python.exe (
  python -m venv venv
  venv\Scripts\pip install -r requirements.txt
)
if not exist .env copy .env.example .env
venv\Scripts\python scale_bridge.py
