@echo off
REM ====================================================================
REM  DIAGNOSTICO.bat  -  averigua que puede hacer de verdad la camara
REM
REM  Antes de correrlo:
REM    1. Conecta la camara nueva
REM    2. Cierra Teams, Zoom, Discord y las pestanas del navegador que
REM       puedan estar usandola (si otro programa la tiene tomada,
REM       el diagnostico falla o da datos falsos)
REM
REM  El script pregunta PRIMERO cual camara usar. No analiza nada hasta
REM  que aprietes S en la correcta.
REM ====================================================================
setlocal
cd /d "%~dp0"

REM --- buscar el Python del entorno; si no esta, usar el del sistema ---
set PY=python
if exist "%~dp0..\.venv\Scripts\python.exe" set PY="%~dp0..\.venv\Scripts\python.exe"
if exist "%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe" set PY="%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe"

if not exist "diagnostico_camara.py" (
    echo.
    echo  ERROR: no encuentro diagnostico_camara.py
    echo  Este .bat tiene que estar en la misma carpeta que el script.
    echo.
    pause
    exit /b 1
)

cls
echo.
echo  ====================================================================
echo    DIAGNOSTICO DE CAMARA  -  ReFacil A05
echo  ====================================================================
echo.
echo   COMO FUNCIONA:
echo.
echo     1. Busca las camaras conectadas.
echo.
echo     2. Te muestra cada una EN VIVO para que elijas:
echo            S = es esta          N = siguiente
echo            Q = escribir el numero a mano
echo        La del notebook te apunta a la cara.
echo        La USB apunta a la pala.
echo.
echo     3. Recien ahi te pide poner la PALA con una BOTELLA encima.
echo        Dejala quieta en la posicion de trabajo.
echo.
echo     4. Analiza. Demora un par de minutos.
echo.
echo   SI LA VENTANA DE VIDEO NO APARECE:
echo     buscala en la barra de tareas, suele abrirse detras.
echo.
echo  ====================================================================
echo.

%PY% diagnostico_camara.py %*
set CODIGO=%ERRORLEVEL%

echo.
if not "%CODIGO%"=="0" (
    echo  ------------------------------------------------------------------
    echo   Algo fallo. Las causas mas comunes:
    echo.
    echo     - Falta OpenCV:   pip install opencv-python
    echo     - Otro programa esta usando la camara  ^(Teams, Zoom, navegador^)
    echo     - La camara se desconecto
    echo.
    echo   Python usado: %PY%
    echo  ------------------------------------------------------------------
) else (
    echo  ------------------------------------------------------------------
    echo   Listo. Quedaron dos cosas en esta carpeta:
    echo.
    echo     informe_camara.json    todos los datos
    echo     muestras\              una foto por cada resolucion
    echo.
    echo   Mandale las dos a Claude para definir la configuracion.
    echo  ------------------------------------------------------------------
)
echo.
pause
