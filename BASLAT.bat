@echo off
cd /d "%~dp0"
start "" http://127.0.0.1:5070
venv\Scripts\python.exe -u app.py
