@echo off
rem ============================================================
rem  ITN Tecnicoapp - lanzador para Windows
rem  Doble clic en este archivo y se abre la app.
rem ============================================================
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo No se encontro Python instalado.
    echo Bajalo de https://www.python.org/downloads/ y tildá "Add to PATH".
    pause
    exit /b 1
)

python main.py
if errorlevel 1 (
    echo.
    echo Algo salio mal. Revisa el mensaje de arriba.
    pause
)
