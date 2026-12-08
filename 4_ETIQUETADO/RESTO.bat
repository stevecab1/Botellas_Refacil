@echo off
REM ====================================================================
REM  RESTO.bat  -  arma el zip de las fotos que faltan por etiquetar
REM
REM  Toma todas las fotos de la sesion y les quita las que ya subiste
REM  (las de para_roboflow). El resto va a un zip para Label Assist.
REM ====================================================================
setlocal
cd /d "%~dp0"

set PY=python
if exist "%~dp0..\.venv\Scripts\python.exe" set PY="%~dp0..\.venv\Scripts\python.exe"
if exist "%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe" set PY="%~dp0..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe"

echo.
%PY% preparar_resto.py
echo.
pause
