@echo off
REM SciTalk Lab — instalacion en Windows (ejecutar una sola vez):
REM   doble clic en scripts\setup-windows.bat  (o desde cmd/PowerShell)
setlocal enabledelayedexpansion
cd /d "%~dp0.."

echo ==^> [1/4] Ollama
set "OLLAMA=ollama"
where ollama >nul 2>nul
if errorlevel 1 (
    if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
        set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
    ) else (
        echo Instalando Ollama con winget...
        winget install -e --id Ollama.Ollama --accept-source-agreements --accept-package-agreements
        if errorlevel 1 (
            echo.
            echo No se pudo instalar automaticamente. Descargalo de:
            echo    https://ollama.com/download
            echo instala, y vuelve a ejecutar este script.
            pause
            exit /b 1
        )
        set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
    )
)

echo ==^> [2/4] Descargando el modelo llama3.2 (~2 GB, solo la primera vez)
"%OLLAMA%" pull llama3.2
if errorlevel 1 (
    echo Si el servidor no estaba corriendo, abre la app "Ollama" del menu Inicio
    echo y vuelve a ejecutar este script.
    pause
    exit /b 1
)

echo ==^> [3/4] Buscando Python 3.10-3.13
set "PYCMD="
for %%V in (3.12 3.11 3.13 3.10) do (
    if not defined PYCMD (
        py -%%V -c "print()" >nul 2>nul && set "PYCMD=py -%%V"
    )
)
if not defined PYCMD (
    python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info < (3,14) else 1)" >nul 2>nul && set "PYCMD=python"
)
if not defined PYCMD (
    echo No se encontro Python 3.10-3.13. Instalalo desde https://www.python.org/downloads/
    echo IMPORTANTE: marca la casilla "Add python.exe to PATH" durante la instalacion.
    pause
    exit /b 1
)

echo ==^> [4/4] Entorno de Python (dependencias)
if not exist ".venv\Scripts\python.exe" (
    %PYCMD% -m venv .venv
)
.venv\Scripts\python.exe -m pip install --upgrade pip -q
.venv\Scripts\python.exe -m pip install -r requirements.txt

echo.
echo ✅ Listo. Para abrir la app: doble clic en scripts\run-windows.bat
echo    (la primera vez que uses el microfono se descargara el modelo de voz, ~460 MB)
pause
