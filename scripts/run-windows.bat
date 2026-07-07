@echo off
REM SciTalk Lab — abrir la app en Windows: doble clic en este archivo
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
    echo Primero ejecuta la instalacion: scripts\setup-windows.bat
    pause
    exit /b 1
)
REM pythonw abre la app sin ventana de consola; si falla, usa python normal
start "" ".venv\Scripts\pythonw.exe" main.py 2>nul || ".venv\Scripts\python.exe" main.py
