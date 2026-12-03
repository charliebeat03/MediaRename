@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (echo Instala Python 3.12 y vuelve a intentarlo.& pause & exit /b 1)
py -3.12 scripts\prueba_estres_100k.py
if errorlevel 1 (echo La prueba no se completo correctamente.) else (echo Prueba de 100 000 archivos completada.)
pause
