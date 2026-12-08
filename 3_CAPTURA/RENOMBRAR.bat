@echo off
REM Corrige un nombre mal puesto en la captura de control.
REM La botella es SIN TAPA (cuello abierto), asi que:
REM   _27.3_1_1_  (con tapa)  ->  _25.5_1_0_  (sin tapa)
setlocal
cd /d "%~dp0sesion_20261124_1425"

set VIEJO=botella_sanluis_1000_27.3_1_1_025.jpg
set NUEVO=botella_sanluis_1000_25.5_1_0_025.jpg

if exist "%NUEVO%" (
    echo Ya estaba renombrado.
) else if exist "%VIEJO%" (
    ren "%VIEJO%" "%NUEVO%"
    echo Listo: %VIEJO%  ->  %NUEVO%
) else (
    echo No encontre el archivo. Puede que ya lo hayas renombrado.
)
echo.
pause
