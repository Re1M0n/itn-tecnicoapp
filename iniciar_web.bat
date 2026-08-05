@echo off
rem ============================================================
rem  ITN Tecnicoapp - modo web (lanzador para Windows)
rem  Doble clic y la app queda en el navegador.
rem  - En esta PC:        http://localhost:8080
rem  - En la red del local: http://IP-de-esta-pc:8080
rem ============================================================
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo No se encontro Python instalado.
    echo Bajalo de https://www.python.org/downloads/ y tilda "Add to PATH".
    pause
    exit /b 1
)

rem --- entorno virtual (solo la primera vez) -------------------
if not exist .venv\Scripts\python.exe (
    echo Creando entorno virtual...
    python -m venv .venv
)
.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
.venv\Scripts\python.exe -m pip install --quiet -r requirements.txt

rem --- interfaz web compilada ----------------------------------
if not exist web\dist\index.html (
    where node >nul 2>nul
    if errorlevel 1 (
        echo.
        echo La interfaz web no esta compilada y no se encontro Node para compilarla.
        echo Opciones:
        echo   1. Baja la version del repo con web\dist incluido (recomendado).
        echo   2. Instala Node.js y volve a abrir este archivo.
        pause
        exit /b 1
    )
    echo Compilando la interfaz web (solo la primera vez)...
    cd web
    call npm install --no-audit --no-fund
    call npm run build
    cd ..
)

echo.
echo  Abri el navegador en:  http://localhost:8080
echo  (Desde otros equipos de la red: http://IP-de-esta-pc:8080)
echo  Para salir: cerra esta ventana o Ctrl+C.
echo.

.venv\Scripts\python.exe main.py --web
if errorlevel 1 (
    echo.
    echo Algo salio mal. Revisa el mensaje de arriba.
    pause
)
