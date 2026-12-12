@echo off
rem Instalador de MIIA SysToolkit en Windows (ADR 0024 y 0026). Doble clic para abrirlo.
rem Usa el Python oficial que viene en la carpeta python: no hace falta instalar nada.
rem Windows pide permiso de administrador y despues se abre el asistente con ventanas.
setlocal
set "MIIA_PY=%~dp0python\pythonw.exe"
set "MIIA_MAIN=%~dp0instalar.py"
if not exist "%MIIA_PY%" (
    echo [MIIA] Falta la carpeta python. Descomprimi el zip completo y abri este archivo desde ahi.
    pause
    exit /b 2
)
echo [MIIA] Abriendo el instalador. Windows va a pedir permiso de administrador.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "$q = [char]34; try { Start-Process -FilePath $env:MIIA_PY -ArgumentList ('-I -B ' + $q + $env:MIIA_MAIN + $q + ' --ventanas') -Verb RunAs -ErrorAction Stop } catch { exit 1 }"
if errorlevel 1 (
    echo [MIIA] Sin ese permiso no se puede preparar el disco. No se toco nada.
    pause
    exit /b 1
)
