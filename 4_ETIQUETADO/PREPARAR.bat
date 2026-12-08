@echo off
REM ====================================================================
REM  PREPARAR.bat  -  arma el lote de fotos para etiquetar en Roboflow
REM
REM  Toma 3 fotos de cada grupo (formato + tapa + limpia), bien
REM  repartidas, y deja un zip listo para subir.
REM ====================================================================
setlocal
cd /d "%~dp0"

set PY=python
if exist "%~dp0..\.venv\Scripts\python.exe" set PY="%~dp0..\.venv\Scripts\python.exe"
if exist "%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe" set PY="%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe"

cls
echo.
echo  ====================================================================
echo    PREPARAR LOTE PARA ROBOFLOW  -  ReFacil A05
echo  ====================================================================
echo.
echo   No se etiquetan las 370 fotos: son horas de trabajo y no hace falta.
echo   Se etiquetan unas 160 bien repartidas, se entrena con ellas un
echo   detector puente, y ese detector dibuja las cajas de las demas.
echo.
echo   Se probo sacarlas solas y no se puede: el PET es transparente, asi
echo   que donde no hay etiqueta la botella se ve igual que la pala.
echo.
echo  ====================================================================
echo.

%PY% preparar_roboflow.py %*

echo.
pause
