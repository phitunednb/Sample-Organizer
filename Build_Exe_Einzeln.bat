@echo off
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul
title Sample Organizer - eine einzige EXE erstellen

echo ============================================
echo   Sample Organizer - eine einzige EXE
echo ============================================
echo.
echo Diese Variante packt alles in EINE Datei. Sie laeuft auch allein
echo auf dem Desktop; der erste Start dauert ein paar Sekunden laenger,
echo weil die App sich dabei in einen Temp-Ordner entpackt.
echo.

set "VPY=%CD%\.venv\Scripts\python.exe"
if not exist "%VPY%" (
    echo [FEHLER] Die virtuelle Umgebung .venv fehlt.
    echo Bitte zuerst Start.bat ausfuehren.
    goto fehler
)

echo [1/3] Erzeuge app_icon.ico nur aus LOGO.png ...
"%VPY%" -c "from PIL import Image; quelle=Image.open('LOGO.png').convert('RGBA'); kante=max(quelle.size); flaeche=Image.new('RGBA',(kante,kante),(0,0,0,0)); flaeche.paste(quelle,((kante-quelle.width)//2,(kante-quelle.height)//2),quelle); ziel=flaeche.resize((256,256),Image.Resampling.LANCZOS); ziel.save('app_icon.ico',format='ICO',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])"
if errorlevel 1 goto icon_fehler

echo [2/3] Pruefe PyInstaller, reportlab, RTL und die benoetigten Pakete ...
"%VPY%" -c "import PyInstaller, reportlab, arabic_reshaper, bidi" >nul 2>nul
if errorlevel 1 (
    echo       Fehlende Pakete werden installiert ...
    "%VPY%" -m pip install --upgrade pip --quiet
    "%VPY%" -m pip install -r requirements.txt
    if errorlevel 1 goto paket_fehler
)

echo [3/3] Baue die eigenstaendige Einzeldatei ...
"%VPY%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --noconsole ^
    --windowed ^
    --onefile ^
    --distpath Einzeln ^
    --name="Sample Organizer" ^
    --version-file=version_info.txt ^
    --icon=app_icon.ico ^
    --add-data "languages.json;." ^
    --add-data "LOGO.png;." ^
    --add-data "Logo SAMPLE ORGANIZER.png;." ^
    --add-data "help_images;help_images" ^
    --add-data "app_icon.ico;." ^
    --collect-all sounddevice ^
    --collect-all soundfile ^
    --collect-all mido ^
    --collect-all reportlab ^
    --collect-all arabic_reshaper ^
    --collect-all bidi ^
    --hidden-import mido.backends.rtmidi ^
    sample_organizer.py
if errorlevel 1 goto build_fehler
if not exist "Einzeln\Sample Organizer.exe" goto build_fehler

rem Temporaere PyInstaller-Dateien entfernen; die EXE bleibt unangetastet.
if exist "Sample Organizer.spec" del /f /q "Sample Organizer.spec"
if exist "build" rmdir /s /q "build"

echo.
echo Fertig: "Einzeln\Sample Organizer.exe"
echo Diese eine Datei kann beliebig verschoben werden, auch auf den Desktop.
echo.
if /i not "%~1"=="--no-pause" pause
exit /b 0

:icon_fehler
echo.
echo [FEHLER] app_icon.ico konnte nicht aus LOGO.png erzeugt werden.
goto fehler

:paket_fehler
echo.
echo [FEHLER] PyInstaller oder die benoetigten Pakete fehlen.
goto fehler

:build_fehler
echo.
echo [FEHLER] Der Build ist fehlgeschlagen. Bitte die Meldungen oben pruefen.
goto fehler

:fehler
echo.
if /i not "%~1"=="--no-pause" pause
exit /b 1
