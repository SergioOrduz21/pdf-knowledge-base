@echo off
setlocal
rem Abre PDF Knowledge Base desde el codigo: trae los cambios de GitHub y abre la ventana.
rem Doble clic y listo. Ver docs/decisions/0021-abrir-bat.md
chcp 65001 >nul
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
set "EXTRAS=docling,formulas"

if not exist "%PY%" (
    echo.
    echo No encuentro el entorno .venv en esta carpeta.
    echo Crealo una sola vez con:
    echo     py -3.12 -m venv .venv
    echo     .venv\Scripts\python.exe -m pip install -e ".[%EXTRAS%]"
    goto fallo
)

where git >nul 2>&1
if errorlevel 1 (
    echo No encuentro git. Abro la version que ya tienes, sin traer cambios.
) else (
    echo Trayendo los ultimos cambios de GitHub...
    git pull --ff-only
    if errorlevel 1 (
        echo.
        echo No pude traer los cambios: sin internet, o cambiaste archivos de esta carpeta.
        echo Abro la version que ya tienes. Si cambiaste algo a proposito, revisalo con: git status
        echo.
    )
)

rem Si cambiaron las dependencias desde la ultima vez, las instalo de nuevo.
fc /b pyproject.toml ".venv\pyproject.instalado" >nul 2>&1
if errorlevel 1 (
    echo Cambiaron las dependencias. Instalando, puede tardar unos minutos...
    "%PY%" -m pip install -e ".[%EXTRAS%]"
    if errorlevel 1 (
        echo.
        echo No pude instalar las dependencias. Revisa el mensaje de arriba.
        goto fallo
    )
    copy /y pyproject.toml ".venv\pyproject.instalado" >nul
)

echo Abriendo la ventana...
"%PY%" -m pdfkb.ui.tk_app
if errorlevel 1 (
    echo.
    echo La ventana se cerro con un error. Revisa el mensaje de arriba.
    goto fallo
)
exit /b 0

:fallo
echo.
pause
exit /b 1
