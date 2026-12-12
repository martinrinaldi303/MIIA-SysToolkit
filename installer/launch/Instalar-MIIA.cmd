@echo off
rem Instalador de MIIA SysToolkit en Windows (ADR 0024). Doble clic para abrirlo.
rem Usa el Python oficial que viene en la carpeta python: no hace falta instalar nada.
setlocal
set "MIIA_SELF=%~f0"
set "MIIA_PY=%~dp0python\python.exe"
if not exist "%MIIA_PY%" (
    echo [MIIA] Falta la carpeta python. Descomprimi el zip completo y abri este archivo desde ahi.
    pause
    exit /b 2
)
fltmc >nul 2>&1
if errorlevel 1 (
    echo [MIIA] Windows va a pedir permiso de administrador para preparar el disco.
    "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "Start-Process -FilePath $env:MIIA_SELF -Verb RunAs"
    exit /b
)
"%MIIA_PY%" -I -B "%~dp0instalar.py" %*
echo.
pause
