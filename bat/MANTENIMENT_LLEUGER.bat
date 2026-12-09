@echo off
setlocal EnableExtensions
chcp 65001 >nul
:: MANTENIMENT_LLEUGER.bat · revisió segura 15/08/2026
:: Temporals antics + cleanmgr documentat. No esborra Prefetch.
:: L'apagat és opcional i ofereix 60 segons per cancel·lar-lo amb shutdown /a.

if /i "%~1"=="--check" goto SELF_CHECK

:: Autoelevació: un doble clic obre el diàleg UAC i reprèn el mateix BAT.
fltmc.exe >nul 2>&1
if errorlevel 1 (
    echo Sol·licitant permisos d'administrador...
    set "SELF_BAT=%~f0"
    powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:SELF_BAT -Verb RunAs"
    exit /b
)

echo ======================================================
echo MANTENIMENT LLEUGER · revisió segura
echo Temporals de més de 2 dies + Neteja de disc
echo ======================================================
echo.

echo 1. Netejant fitxers antics de Windows\Temp...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$limit=(Get-Date).AddDays(-2); $f=@(Get-ChildItem -LiteralPath (Join-Path $env:WINDIR 'Temp') -File -Recurse -Force -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -lt $limit -and -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) }); $f | Remove-Item -Force -ErrorAction SilentlyContinue; $n=@($f | Where-Object { -not (Test-Path -LiteralPath $_.FullName) }).Count; Write-Output ('Fitxers temporals esborrats: ' + $n)"
if errorlevel 1 (
    echo    AVÍS: la neteja ha retornat un error; alguns fitxers poden haver quedat intactes.
) else (
    echo    Els fitxers recents o en ús es conserven.
)
echo.

echo 2. Netejant fitxers antics del TEMP de l'usuari...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$limit=(Get-Date).AddDays(-2); $f=@(Get-ChildItem -LiteralPath $env:TEMP -File -Recurse -Force -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -lt $limit -and -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) }); $f | Remove-Item -Force -ErrorAction SilentlyContinue; $n=@($f | Where-Object { -not (Test-Path -LiteralPath $_.FullName) }).Count; Write-Output ('Fitxers temporals esborrats: ' + $n)"
if errorlevel 1 (
    echo    AVÍS: la neteja ha retornat un error; alguns fitxers poden haver quedat intactes.
) else (
    echo    Els fitxers recents o en ús es conserven.
)
echo.

echo 3. Neteja de disc. Es buidarà la Paperera de reciclatge.
choice /C SN /N /M "Vols executar cleanmgr? [S/N] "
if errorlevel 2 goto CLEANMGR_SKIPPED
cleanmgr.exe /verylowdisk
set "CLEANMGR_RC=%ERRORLEVEL%"
if not "%CLEANMGR_RC%"=="0" (
    echo    AVÍS: cleanmgr ha acabat amb codi %CLEANMGR_RC%.
) else (
    echo    Fet.
)
:CLEANMGR_SKIPPED
echo.

echo NOTA: Prefetch no s'esborra. Windows el manté i el fa servir per accelerar arrencades.
echo.
echo ======================================================
echo MANTENIMENT LLEUGER COMPLETAT.
echo ======================================================
echo Si tries S, el compte enrere de 60 segons forçarà el tancament de les aplicacions.
echo Guarda abans qualsevol feina oberta.
choice /C SN /N /M "Vols apagar l'ordinador d'aquí a 60 segons? [S/N] "
if errorlevel 2 goto NO_SHUTDOWN

shutdown.exe /s /t 60 /c "Manteniment lleuger completat. Apagant l'equip..."
echo Apagat programat. Per cancel·lar-lo: shutdown /a
pause
exit /b 0

:NO_SHUTDOWN
echo Cap apagat programat.
pause
exit /b 0

:SELF_CHECK
echo [CHECK] MANTENIMENT LLEUGER
where powershell.exe >nul 2>&1 || (echo [FAIL] powershell.exe no trobat & exit /b 1)
where cleanmgr.exe >nul 2>&1 || (echo [FAIL] cleanmgr.exe no trobat & exit /b 1)
where shutdown.exe >nul 2>&1 || (echo [FAIL] shutdown.exe no trobat & exit /b 1)
where fltmc.exe >nul 2>&1 || (echo [FAIL] fltmc.exe no trobat & exit /b 1)
echo [OK] Dependències presents. Mode check: no s'ha netejat ni apagat res.
exit /b 0

