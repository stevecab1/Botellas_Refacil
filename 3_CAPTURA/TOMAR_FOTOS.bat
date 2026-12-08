@echo off
REM ====================================================================
REM  TOMAR_FOTOS.bat  -  captura del dataset con la camara nueva
REM
REM  Necesita 2_CALIBRACION\escala.json (de ahi saca el foco y la camara).
REM
REM  ANTES DE CORRER:
REM    - Cierra Teams, Zoom y el navegador
REM    - Ten las luces encendidas y en su posicion definitiva
REM ====================================================================
setlocal
cd /d "%~dp0"

set PY=python
if exist "%~dp0..\.venv\Scripts\python.exe" set PY="%~dp0..\.venv\Scripts\python.exe"
if exist "%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe" set PY="%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe"

if not exist "..\2_CALIBRACION\escala.json" (
    echo.
    echo  ERROR: falta 2_CALIBRACION\escala.json
    echo  Corre primero CALIBRAR.bat. De ahi salen el foco y la camara
    echo  que este programa tiene que usar.
    echo.
    pause
    exit /b 1
)

if not exist "botellas.json" (
    echo.
    echo  ERROR: falta botellas.json en esta carpeta.
    echo.
    pause
    exit /b 1
)

cls
echo.
echo  ====================================================================
echo    TOMAR FOTOS  -  ReFacil A05
echo  ====================================================================
echo.
echo   COMO SE USA:
echo.
echo     Eliges FORMATO, TAPA y ESTADO una sola vez, y despues sacas
echo     todas las fotos que quieras de esa botella con ESPACIO.
echo     El nombre del archivo se arma solo.
echo.
echo     Cambia de estado SOLO cuando cambies de botella.
echo.
echo   TECLAS:
echo     ESPACIO   sacar la foto
echo     F         elegir el formato  ^(lista sobre el video^)
echo     T         con tapa / sin tapa
echo     S         limpia / sucia
echo     P         escribir el peso a mano
echo     + / -     ajustar el foco
echo     Q         salir
echo.
echo   LA NITIDEZ:
echo     Arriba a la derecha hay una barra de NITIDEZ. Si esta en rojo,
echo     la imagen esta desenfocada: ajusta con + y - hasta que suba
echo     al maximo y quede verde.
echo.
echo     Revisala ANTES de empezar. Quinientas fotos borrosas no se
echo     notan hasta que las abres, y para entonces es un dia perdido.
echo.
echo   EL PESO:
echo     Si la botella esta LIMPIA, el peso sale solo del catalogo.
echo     Si esta SUCIA pesa mas, asi que hay que pesarla en la balanza
echo     y escribirlo con P. El programa te lo recuerda en pantalla.
echo.
echo   TODO SE ESCRIBE EN LA VENTANA DEL VIDEO, no en esta ventana negra.
echo     El numero del formato y el peso se teclean sobre el video.
echo     ENTER acepta, ESC cancela, BORRAR corrige.
echo.
echo   LA CAMARA:
echo     Queda clavada: misma resolucion, mismo foco, misma exposicion
echo     y mismo balance de blancos en todas las fotos. Si cambian entre
echo     foto y foto, el modelo aprende la luz en vez de la botella.
echo.
echo  ====================================================================
echo.

%PY% tomar_fotos.py %*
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
    echo   Las fotos quedaron en una carpeta sesion_AAAAMMDD_HHMM
    echo   dentro de 3_CAPTURA, junto con sesion.json.
    echo  ------------------------------------------------------------------
)
echo.
pause
