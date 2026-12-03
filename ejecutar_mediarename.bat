@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title MediaRename - Inicio y limpieza de base de datos

echo ======================================================
echo MediaRename - Preparando inicio
 echo ======================================================

where py >nul 2>nul
if errorlevel 1 (
  echo ERROR: No se encontro el launcher de Python.
  echo Instala Python 3.12 x64 y marca "Add Python to PATH".
  pause
  exit /b 1
)
py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo ERROR: MediaRename requiere Python 3.12.
  pause
  exit /b 1
)

REM Instala las dependencias principales solo cuando hacen falta.
py -3.12 -c "import PyQt5" >nul 2>nul
if errorlevel 1 (
  echo Instalando dependencias principales...
  py -3.12 -m pip install -r requirements.txt
  if errorlevel 1 goto :error
)

REM La base se respalda antes de reiniciarse. Esto borra configuracion,
REM historial, alias y correcciones locales; NO toca los videos ni el modelo.
if defined LOCALAPPDATA (
  set "DBDIR=%LOCALAPPDATA%\MediaRename"
) else (
  set "DBDIR=%APPDATA%\MediaRename"
)
if not exist "%DBDIR%" mkdir "%DBDIR%"
if not exist "%DBDIR%\rc3_first_clean_done.flag" (
if exist "%DBDIR%\mediarename.db" (
  for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "STAMP=%%i"
  if not defined STAMP set "STAMP=backup"
  if not exist "%DBDIR%\backups" mkdir "%DBDIR%\backups"
  echo Respaldando base anterior...
  copy /y "%DBDIR%\mediarename.db" "%DBDIR%\backups\mediarename_pre_reset_!STAMP!.db" >nul
  if exist "%DBDIR%\mediarename.db-wal" copy /y "%DBDIR%\mediarename.db-wal" "%DBDIR%\backups\mediarename_pre_reset_!STAMP!.db-wal" >nul
  if exist "%DBDIR%\mediarename.db-shm" copy /y "%DBDIR%\mediarename.db-shm" "%DBDIR%\backups\mediarename_pre_reset_!STAMP!.db-shm" >nul
  if errorlevel 1 (
    echo ERROR: No se pudo respaldar la base. Se cancela el reinicio.
    pause
    exit /b 1
  )
  del /q "%DBDIR%\mediarename.db" 2>nul
  del /q "%DBDIR%\mediarename.db-wal" 2>nul
  del /q "%DBDIR%\mediarename.db-shm" 2>nul
  echo Base de datos reiniciada. Respaldo guardado en: "%DBDIR%\backups"
) else (
  echo No habia una base anterior; se creara una nueva.
)
echo limpieza_inicial_completada>"%DBDIR%\rc3_first_clean_done.flag"
) else (
  echo La limpieza inicial ya se realizo; se conserva tu base de datos actual.
)

REM Si se copio el ZIP de Colab o ya se extrajo el modelo, instala dependencias opcionales.
if exist "modelo\mediarename_vectorizer.joblib" goto :model_deps
if exist "modelo\mediarename_hybrid_training_bundle.zip" goto :model_deps
goto :after_model_deps
:model_deps
py -3.12 -c "import sklearn, scipy, joblib, pandas, pyarrow" >nul 2>nul
if errorlevel 1 (
  echo Instalando dependencias opcionales del modelo...
  py -3.12 -m pip install -r requirements-model.txt
  if errorlevel 1 echo AVISO: No se pudieron instalar dependencias del modelo. La app seguira con reglas.
)
:after_model_deps

echo.
echo Iniciando MediaRename...
py -3.12 main.py
if errorlevel 1 goto :error
exit /b 0

:error
echo.
echo MediaRename no pudo iniciarse. Revisa el mensaje anterior.
pause
exit /b 1
