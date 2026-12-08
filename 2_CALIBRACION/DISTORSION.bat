@echo off
REM ====================================================================
REM  DISTORSION.bat  -  la misma botella, ¿mide distinto segun donde caiga?
REM
REM  Necesita que ya exista escala.json (correr antes CALIBRAR.bat).
REM  Usa el mismo foco y la misma resolucion que la calibracion.
REM ====================================================================
setlocal
cd /d "%~dp0"

set PY=python
if exist "%~dp0..\.venv\Scripts\python.exe" set PY="%~dp0..\.venv\Scripts\python.exe"
if exist "%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe" set PY="%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe"

if not exist "escala.json" (
    echo.
    echo  ERROR: falta escala.json
    echo  Corre primero CALIBRAR.bat, que es el que guarda el foco
    echo  y la escala que este programa necesita.
    echo.
    pause
    exit /b 1
)

cls
echo.
echo  ====================================================================
echo    MEDIR LA DISTORSION DEL LENTE  -  ReFacil A05
echo  ====================================================================
echo.
echo   QUE RESPONDE:
echo     La misma botella, ¿mide distinto segun donde caiga en el cuadro?
echo     Los lentes angulares estiran mas los bordes que el centro.
echo.
echo   QUE VAS A HACER:
echo     Tres fotos de la MISMA regla:
echo        1. en el extremo IZQUIERDO de la pala
echo        2. en el CENTRO
echo        3. en el extremo DERECHO
echo     En cada una marcas los mismos dos puntos, y el programa compara.
echo.
echo   DOS COSAS QUE HAY QUE RESPETAR:
echo.
echo     1. La regla SIEMPRE apoyada en el FONDO de la pala, nunca
echo        montada sobre la pared curva. Si sube, se acerca a la camara
echo        y se ve mas grande: medirias la altura, no el lente.
echo.
echo     2. Marca SIEMPRE las mismas dos marcas: el 0 y el 30.
echo.
echo   TECLAS:
echo     ESPACIO = congelar     ENTER = aceptar y pasar a la siguiente
echo     C = borrar puntos      R = repetir la foto      Q = salir
echo.
echo   El foco queda clavado en el valor de la calibracion, para que las
echo   tres fotos salgan con el mismo aumento.
echo.
echo  ====================================================================
echo.

%PY% medir_distorsion.py %*
set CODIGO=%ERRORLEVEL%

echo.
if not "%CODIGO%"=="0" (
    echo  ------------------------------------------------------------------
    echo   Algo fallo. Causas comunes:
    echo     - Otro programa esta usando la camara
    echo     - Falta OpenCV:   pip install opencv-python
    echo   Python usado: %PY%
    echo  ------------------------------------------------------------------
) else (
    echo  ------------------------------------------------------------------
    echo   Si lo completaste, quedaron en esta carpeta:
    echo     distorsion.json              el resultado
    echo     distorsion_izquierda.jpg
    echo     distorsion_centro.jpg
    echo     distorsion_derecha.jpg
    echo  ------------------------------------------------------------------
)
echo.
pause
