@echo off
REM ====================================================================
REM  CALIBRAR.bat  -  le ensenia a la camara cuanto mide un pixel
REM
REM  ANTES DE CORRER ESTO:
REM    1. Apoya una REGLA a lo largo de la pala, DENTRO del cajon
REM    2. Que quede plana y apoyada en la pala (no en el aire)
REM    3. Cierra Teams, Zoom y el navegador
REM ====================================================================
setlocal
cd /d "%~dp0"

set PY=python
if exist "%~dp0..\.venv\Scripts\python.exe" set PY="%~dp0..\.venv\Scripts\python.exe"
if exist "%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe" set PY="%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe"

if not exist "calibrar_escala.py" (
    echo.
    echo  ERROR: no encuentro calibrar_escala.py
    echo.
    pause
    exit /b 1
)

cls
echo.
echo  ====================================================================
echo    CALIBRAR LA ESCALA  -  ReFacil A05
echo  ====================================================================
echo.
echo   PARA QUE SIRVE:
echo     La camara solo ve pixeles, no sabe que es un centimetro.
echo     Mostrandole una regla, aprende cuantos centimetros vale un pixel.
echo     Se hace UNA sola vez, porque la camara esta fija.
echo.
echo   ANTES DE SEGUIR:
echo     Apoya una regla a lo largo de la pala, DENTRO del cajon.
echo     Tiene que quedar plana y APOYADA EN LA PALA, a la misma altura
echo     a la que van a quedar las botellas.
echo.
echo   PASOS:
echo     1. Elige la camara EN VIVO:
echo            S = es esta    N = siguiente    Q = escribir el numero
echo        La del notebook te apunta a la cara. La USB apunta a la pala.
echo        No se calibra nada hasta que aprietes S en la correcta.
echo     2. Cuando veas bien la regla, aprieta ESPACIO para congelar
echo     3. Clic en DOS marcas de la regla, bien separadas
echo        ^(por ejemplo el 0 y el 15 - mientras mas lejos, mejor^)
echo     4. Aprieta M y escribe cuantos cm hay entre esos dos puntos
echo     5. Aprieta S para guardar
echo.
echo   Hay una LUPA abajo a la derecha para clicar con precision.
echo.
echo  ====================================================================
echo.

%PY% calibrar_escala.py %*
set CODIGO=%ERRORLEVEL%

echo.
if not "%CODIGO%"=="0" (
    echo  ------------------------------------------------------------------
    echo   Algo fallo. Causas comunes:
    echo     - Falta OpenCV:   pip install opencv-python
    echo     - Otro programa esta usando la camara
    echo   Python usado: %PY%
    echo  ------------------------------------------------------------------
) else (
    echo  ------------------------------------------------------------------
    echo   Si guardaste, quedaron en esta carpeta:
    echo     foto_calibracion.jpg   la foto
    echo     escala.json            el resultado
    echo  ------------------------------------------------------------------
)
echo.
pause
