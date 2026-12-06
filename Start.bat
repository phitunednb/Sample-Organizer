@echo off
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul
title Sample Organizer

echo ============================================
echo   Sample Organizer
echo ============================================
echo.

set "PYAUFRUF="

for %%V in (314 313 312 311 310) do (
    if not defined PYAUFRUF (
        if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set PYAUFRUF="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
    )
    if not defined PYAUFRUF (
        if exist "%PROGRAMFILES%\Python%%V\python.exe" set PYAUFRUF="%PROGRAMFILES%\Python%%V\python.exe"
    )
)

if not defined PYAUFRUF (
    py -3 -c "import sys" >nul 2>nul
    if not errorlevel 1 set "PYAUFRUF=py -3"
)

if not defined PYAUFRUF (
    where python >nul 2>nul
    if not errorlevel 1 (
        for /f "delims=" %%P in ('where python 2^>nul') do (
            if not defined PYAUFRUF (
                echo %%P | findstr /i "WindowsApps" >nul
                if errorlevel 1 set PYAUFRUF="%%P"
            )
        )
    )
)

if defined PYAUFRUF goto python_bereit

echo Python 3 wurde auf diesem Rechner nicht gefunden.
echo.
where winget >nul 2>nul
if errorlevel 1 goto ohne_python

choice /c jn /n /m "Python 3 jetzt automatisch ueber winget installieren? [J/N] "
if errorlevel 2 goto ohne_python

echo.
echo Python wird installiert - das kann ein paar Minuten dauern ...
winget install --id Python.Python.3.12 --exact --source winget --accept-package-agreements --accept-source-agreements

for %%V in (313 312 311 310) do (
    if not defined PYAUFRUF (
        if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set PYAUFRUF="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
    )
)
if not defined PYAUFRUF goto neu_starten
goto python_bereit

:neu_starten
echo.
echo Python wurde installiert. Bitte dieses Fenster schliessen und Start.bat erneut oeffnen.
echo.
pause
exit /b 0

:ohne_python
echo.
echo [FEHLER] Ohne Python 3 kann das Programm nicht starten.
echo Bitte Python 3.12 von https://www.python.org/downloads/windows/ installieren
echo und beim Setup die Option "Add python.exe to PATH" aktivieren.
echo.
pause
exit /b 1

:python_bereit
echo [1/3] Richte die Umgebung ein ...
if not exist ".venv\Scripts\python.exe" (
    %PYAUFRUF% -m venv .venv
    if errorlevel 1 goto umgebung_fehler
)
set "VPY=%CD%\.venv\Scripts\python.exe"

echo [2/3] Pruefe die benoetigten Pakete ...
"%VPY%" -c "import customtkinter, numpy, soundfile, sounddevice, PIL, mido, reportlab, arabic_reshaper, bidi" >nul 2>nul
if errorlevel 1 (
    echo       Erster Start: Pakete werden installiert, das dauert ein paar Minuten ...
    "%VPY%" -m pip install --upgrade pip --quiet
    "%VPY%" -m pip install -r requirements.txt
    if errorlevel 1 goto pakete_fehler
    echo       Installation abgeschlossen.
) else (
    echo       Alle Pakete sind bereits vorhanden.
)

echo [3/3] Starte den Sample Organizer ...
echo.
"%VPY%" "sample_organizer.py"
if errorlevel 1 pause
exit /b 0

:umgebung_fehler
echo.
echo [FEHLER] Die Umgebung konnte nicht erstellt werden.
echo Bitte pruefen, ob Python 3 vollstaendig installiert ist.
echo.
pause
exit /b 1

:pakete_fehler
echo.
echo [FEHLER] Die Installation der Pakete ist fehlgeschlagen.
echo Bitte die Internetverbindung pruefen und Start.bat erneut ausfuehren.
echo.
pause
exit /b 1
