@echo off
setlocal
cd /d "%~dp0"
python --version
if errorlevel 1 (
  echo No se encontro Python. Instala Python 3.12 y vuelve a ejecutar este archivo.
  pause
  exit /b 1
)
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo No se pudieron instalar las dependencias.
  pause
  exit /b 1
)
echo Dependencias instaladas correctamente.
pause
