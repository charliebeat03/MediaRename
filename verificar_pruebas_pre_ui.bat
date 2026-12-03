@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo No se encontro Python. Instala Python 3.12 y vuelve a ejecutar este archivo.
  pause
  exit /b 1
)
python -m pip install -r requirements.txt
if errorlevel 1 goto error
python -m pip install -r requirements-dev.txt
if errorlevel 1 goto error
python -m pytest -q
if errorlevel 1 goto error
echo.
echo BATERIA DE PRUEBAS COMPLETADA.
pause
exit /b 0
:error
echo.
echo HUBO UN ERROR. Copia el mensaje anterior para revisarlo.
pause
exit /b 1
