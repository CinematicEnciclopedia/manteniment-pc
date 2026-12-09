@echo off
setlocal EnableExtensions
chcp 65001 >nul
:: MANTENIMENT_SISTEMIC.bat · revisió segura 15/08/2026
:: Ordre Microsoft: DISM /RestoreHealth abans de SFC /scannow.
:: Timeout de DISM: 90 minuts, limitat exclusivament al procés iniciat per aquest BAT.
:: CHKDSK rutinari: /scan en línia; no programa /f /r /x ni reinicia automàticament.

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
echo MANTENIMENT SISTÈMIC · DISM + SFC
echo ======================================================
echo.

echo 1. Preparant Windows Update i BITS per a DISM...
sc.exe query wuauserv | find "RUNNING" >nul 2>&1
if errorlevel 1 net start wuauserv >nul 2>&1
sc.exe query bits | find "RUNNING" >nul 2>&1
if errorlevel 1 net start bits >nul 2>&1

sc.exe query bits | find "RUNNING" >nul 2>&1
if errorlevel 1 (
    echo    AVÍS: BITS no està actiu. DISM pot fallar si necessita Windows Update.
) else (
    echo    BITS operatiu.
)
echo.

echo 2. Reparant la imatge de Windows amb DISM...
echo    Temps màxim: 90 minuts. El resultat complet quedarà als logs.
set "DISM_OUT=%TEMP%\dism_restorehealth_%RANDOM%_out.log"
set "DISM_ERR=%TEMP%\dism_restorehealth_%RANDOM%_err.log"

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p=Start-Process -FilePath (Join-Path $env:WINDIR 'System32\Dism.exe') -ArgumentList '/Online','/Cleanup-Image','/RestoreHealth' -RedirectStandardOutput $env:DISM_OUT -RedirectStandardError $env:DISM_ERR -PassThru -WindowStyle Hidden; $null=$p.Handle; $finished=$p.WaitForExit(5400000); if(-not $finished){ & taskkill.exe /PID $p.Id /T /F | Out-Null; exit 124 }; $p.WaitForExit(); exit $p.ExitCode"
set "DISM_RC=%ERRORLEVEL%"

echo.
echo --- Sortida de DISM: %DISM_OUT% ---
if exist "%DISM_OUT%" type "%DISM_OUT%"
if exist "%DISM_ERR%" (
    for %%A in ("%DISM_ERR%") do if %%~zA GTR 0 (
        echo --- Errors de DISM: %DISM_ERR% ---
        type "%DISM_ERR%"
    )
)
echo --- Fi de DISM ---
echo.

if "%DISM_RC%"=="124" goto DISM_TIMEOUT
if "%DISM_RC%"=="3010" (
    set "NEEDS_REBOOT=1"
    echo DISM completat correctament; Windows recomana reiniciar.
) else if not "%DISM_RC%"=="0" (
    goto DISM_FAILED
) else (
    echo DISM completat correctament.
)
echo.

echo 3. Verificant i reparant fitxers protegits amb SFC...
sfc.exe /scannow
set "SFC_RC=%ERRORLEVEL%"
if not "%SFC_RC%"=="0" (
    echo AVÍS: SFC ha acabat amb codi %SFC_RC%. Revisa el missatge anterior.
) else (
    echo SFC completat.
)
echo.

echo 4. CHKDSK opcional i segur, en línia, sense reinici ni desmuntatge.
choice /C SN /N /M "Vols executar chkdsk C: /scan ara? [S/N] "
if errorlevel 2 goto CHKDSK_SKIPPED

chkdsk.exe C: /scan
set "CHKDSK_RC=%ERRORLEVEL%"
if not "%CHKDSK_RC%"=="0" (
    echo AVÍS: CHKDSK ha detectat una incidència o no ha pogut completar l'escaneig.
    echo No s'ha programat cap reparació profunda ni cap reinici automàtic.
) else (
    echo CHKDSK /scan completat sense incidències reportades.
)
goto SUMMARY

:CHKDSK_SKIPPED
echo CHKDSK omès.
goto SUMMARY

:DISM_TIMEOUT
echo ======================================================
echo ERROR: DISM ha superat 90 minuts.
echo S'ha tancat només el procés iniciat per aquest BAT, no altres processos DISM.
echo Logs: %DISM_OUT% i %DISM_ERR%
echo SFC no s'executa perquè la reparació de la imatge no ha acabat.
echo ======================================================
pause
exit /b 124

:DISM_FAILED
echo ======================================================
echo ERROR: DISM ha fallat amb codi %DISM_RC%.
echo Logs: %DISM_OUT% i %DISM_ERR%
echo SFC no s'executa fins que DISM quedi resolt.
echo ======================================================
pause
exit /b %DISM_RC%

:SUMMARY
echo.
echo ======================================================
echo MANTENIMENT SISTÈMIC FINALITZAT.
echo DISM=%DISM_RC% · SFC=%SFC_RC%
if defined CHKDSK_RC echo CHKDSK_SCAN=%CHKDSK_RC%
if defined NEEDS_REBOOT echo Windows recomana reiniciar per completar DISM.
echo Cap reinici ni apagat s'ha programat automàticament.
echo ======================================================
pause
if not "%SFC_RC%"=="0" exit /b %SFC_RC%
if defined CHKDSK_RC if not "%CHKDSK_RC%"=="0" exit /b %CHKDSK_RC%
exit /b 0

:SELF_CHECK
echo [CHECK] MANTENIMENT SISTÈMIC
where powershell.exe >nul 2>&1 || (echo [FAIL] powershell.exe no trobat & exit /b 1)
where dism.exe >nul 2>&1 || (echo [FAIL] dism.exe no trobat & exit /b 1)
where sfc.exe >nul 2>&1 || (echo [FAIL] sfc.exe no trobat & exit /b 1)
where chkdsk.exe >nul 2>&1 || (echo [FAIL] chkdsk.exe no trobat & exit /b 1)
where taskkill.exe >nul 2>&1 || (echo [FAIL] taskkill.exe no trobat & exit /b 1)
where fltmc.exe >nul 2>&1 || (echo [FAIL] fltmc.exe no trobat & exit /b 1)
echo [OK] Dependències presents. Mode check: no s'ha reparat, escanejat ni reiniciat res.
exit /b 0

