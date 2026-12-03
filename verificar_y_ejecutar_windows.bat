@echo off
setlocal
cd /d "%~dp0"

echo MediaRename - comprobacion del entorno
py -3.12 --version
if errorlevel 1 goto :error

py -3.12 -c "import PyQt5; print('PyQt5: OK')"
if errorlevel 1 (
  echo PyQt5 no esta instalado. Ejecuta instalar_dependencias.bat.
  goto :error
)

py -3.12 -c "import sqlite3; print('SQLite:', sqlite3.sqlite_version)"
if errorlevel 1 goto :error

py -3.12 -c "from mediarename.core.organizer import Organizer; from mediarename.data.database import Database; print('Nucleo MediaRename: OK')"
if errorlevel 1 goto :error

echo.
echo Entorno basico correcto. Iniciando MediaRename...
py -3.12 main.py
exit /b %errorlevel%

:error
echo.
echo Comprobacion incompleta. Corrige el error indicado.
pause
exit /b 1
