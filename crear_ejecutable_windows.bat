@echo off
setlocal EnableExtensions
cd /d "%~dp0"

title MediaRename - Crear version portable

echo ============================================================
echo  MediaRename 1.0.0 RC4.8 - Compilador para Windows x64
echo ============================================================
echo.
echo Este proceso instala las herramientas de compilacion en .venv-build,
echo ejecuta las pruebas y genera una carpeta portable sin instalar
echo Python ni dependencias en el PC donde se vaya a ejecutar.
echo.

where py >nul 2>nul
if errorlevel 1 (
  echo ERROR: No se encontro el launcher "py".
  echo Instala Python 3.12 x64 para construir la aplicacion.
  pause
  exit /b 1
)

py -3.12 --version
if errorlevel 1 (
  echo ERROR: Se requiere Python 3.12 x64.
  pause
  exit /b 1
)

if not exist ".venv-build\Scripts\python.exe" (
  echo [1/5] Creando entorno de compilacion...
  py -3.12 -m venv .venv-build
  if errorlevel 1 goto :error
)

echo [2/5] Instalando dependencias de la aplicacion y PyInstaller...
".venv-build\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
".venv-build\Scripts\python.exe" -m pip install -r requirements.txt -r requirements-dev.txt pyinstaller
if errorlevel 1 goto :error

echo [3/5] Ejecutando pruebas...
".venv-build\Scripts\python.exe" -m pytest -q -k "not stress_scan_50000_video_metadata_files"
if errorlevel 1 goto :error

echo [4/5] Empaquetando la aplicacion y el modelo local...
".venv-build\Scripts\pyinstaller.exe" --noconfirm --clean --windowed --onedir --name "Media Rename" --icon "assets\mediarename.ico" main.py
if errorlevel 1 goto :error

echo [5/5] Preparando la carpeta final MediaRename...
if exist "dist\MediaRename" rmdir /s /q "dist\MediaRename"
if exist "dist\Media Rename" (
  move "dist\Media Rename" "dist\MediaRename"
  if errorlevel 1 goto :error
) else (
  echo ERROR: PyInstaller no genero la carpeta esperada.
  goto :error
)

echo.
echo ============================================================
echo  COMPILACION COMPLETADA
echo  Carpeta: dist\MediaRename
echo  Ejecutable: dist\MediaRename\Media Rename.exe
echo ============================================================
echo.
echo Copia la carpeta MediaRename completa al otro PC.
echo No copies solamente el EXE: tambien necesita los archivos internos.
pause
exit /b 0

:error
echo.
echo ERROR: La compilacion se detuvo. Revisa el mensaje anterior.
pause
exit /b 1
