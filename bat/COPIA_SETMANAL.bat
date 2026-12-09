@echo off
setlocal EnableExtensions
chcp 65001 >nul
title COPIA_SETMANAL

REM COPIA_SETMANAL.bat
REM Copia setmanal a Google Drive: un zip per setmana amb la data al nom,
REM 6 copies (35 dies) com a molt, SHA-256 al costat de cada zip, mode --check.
REM El motor es bat\copia_drive.py (nomes biblioteca estandard de Python).
REM Novetat de la v6: tambe troba el Drive si la carpeta es diu
REM "La meva unitat" o "Mi unidad", a qualsevol lletra de disc.
REM Aquest .bat no esborra res per si sol: la rotacio la fa el motor
REM despres de verificar el zip nou.

set "BASE=%~dp0"
set "MOTOR=%BASE%copia_drive.py"
set "CONFIG=%BASE%..\config\ORIGENS.txt"

if not exist "%MOTOR%" (
  echo [ERROR] No trobo el motor: "%MOTOR%"
  exit /b 1
)
if not exist "%CONFIG%" (
  echo [ERROR] No trobo el config: "%CONFIG%"
  exit /b 1
)

set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY (
  echo [ERROR] No hi ha Python al PATH. Cal instal-lar-lo.
  exit /b 1
)

REM Exemples:
REM   COPIA_SETMANAL.bat --check
REM   COPIA_SETMANAL.bat
REM   COPIA_SETMANAL.bat --dest "<Drive>\La meva unitat\COPIA_SETMANAL" --date 2026-12-08
%PY% "%MOTOR%" --config "%CONFIG%" %*
set "RC=%ERRORLEVEL%"
echo.
echo [COPIA_SETMANAL v7] codi de sortida: %RC%
exit /b %RC%
