@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo MediaRename - Empaquetado para Windows x64
echo ==========================================

where py >nul 2>nul
if errorlevel 1 (
  echo ERROR: No se encontro el launcher "py".
  echo Instala Python 3.12 x64 y vuelve a intentarlo.
  pause
  exit /b 1
)

py -3.12 --version
if errorlevel 1 (
  echo ERROR: Se requiere Python 3.12 x64.
  pause
  exit /b 1
)

if not exist ".venv-build" (
  py -3.12 -m venv .venv-build
  if errorlevel 1 goto :error
)

call ".venv-build\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 goto :error
python -m pip install -r requirements.txt -r requirements-dev.txt pyinstaller
if errorlevel 1 goto :error

echo.
echo Ejecutando pruebas automatizadas...
python -m pytest -q
if errorlevel 1 goto :error

echo.
echo Construyendo ejecutable...
pyinstaller --noconfirm --clean --windowed --name MediaRename --icon assets\mediarename.ico --onedir main.py
if errorlevel 1 goto :error

echo.
echo LISTO: dist\MediaRename\MediaRename.exe
echo Distribuye la carpeta completa dist\MediaRename, no solo el EXE.
pause
exit /b 0

:error
echo.
echo ERROR: El proceso se detuvo. Revisa el mensaje anterior.
pause
exit /b 1
