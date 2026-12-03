@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title MediaRename - Inicio seguro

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

REM La base de datos es persistente: nunca se borra ni reinicia al iniciar.
REM Las migraciones de Database actualizan el esquema conservando historial,
REM alias, correcciones manuales y preferencias existentes.
if defined LOCALAPPDATA (
  set "DBDIR=%LOCALAPPDATA%\MediaRename"
) else (
  set "DBDIR=%APPDATA%\MediaRename"
)
if not exist "%DBDIR%" mkdir "%DBDIR%"
echo Se conservaran la base de datos, las preferencias y el historial existentes.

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
