@echo off
REM ====================================================================
REM  TIEMPO_REAL.bat  -  detectar botellas EN VIVO con la camara
REM
REM  Necesita:
REM    - 2_CALIBRACION\escala.json      (foco y camara)
REM    - 5_PROGRAMA\trabajo\final\detector_final.pt   (el modelo)
REM
REM  ANTES DE CORRER: cierra Teams, Zoom y el navegador (usan la camara).
REM ====================================================================
setlocal
cd /d "%~dp0"

set PY=python
if exist "%~dp0..\.venv\Scripts\python.exe" set PY="%~dp0..\.venv\Scripts\python.exe"
if exist "%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe" set PY="%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe"

if not exist "..\5_PROGRAMA\trabajo\final\detector_final.pt" (
    echo.
    echo  ERROR: falta el modelo entrenado:
    echo     5_PROGRAMA\trabajo\final\detector_final.pt
    echo  Corre primero el paso 5 ^(entrenar_final.py^).
    echo.
    pause
    exit /b 1
)

cls
echo.
echo  ====================================================================
echo    REFACIL  -  DETECCION EN TIEMPO REAL
echo  ====================================================================
echo.
echo   Pon una botella en el cajon. Cuando se vea estable, arriba
echo   aparece el VEREDICTO ^(con tapa / sin tapa^) y se guarda una
echo   linea en veredictos.csv.
echo.
echo   Saca la botella y pon otra para un veredicto nuevo.
echo.
echo   Tecla Q sobre el video para salir.
echo.
echo  ====================================================================
echo.

%PY% tiempo_real.py %*
set CODIGO=%ERRORLEVEL%

echo.
if not "%CODIGO%"=="0" (
    echo  ------------------------------------------------------------------
    echo   Algo fallo. Causas comunes:
    echo     - Otro programa esta usando la camara ^(cierra Teams/Zoom^)
    echo     - La camara no es la 0: prueba  TIEMPO_REAL.bat --camara 1
    echo   Python usado: %PY%
    echo  ------------------------------------------------------------------
)
echo.
pause
