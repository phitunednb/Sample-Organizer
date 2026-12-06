#!/bin/bash
#
# Sample Organizer - macOS-App erstellen
# Erzeugt "Sample Organizer.app" und Sample_Organizer_macOS.zip
#
# Start auf einem Mac im Projektordner:
#   chmod +x Build_MacOS.command   (nur einmal noetig)
#   ./Build_MacOS.command
#
set -uo pipefail
cd "$(dirname "$0")" || exit 1

TITEL="Sample Organizer"
APP="$TITEL.app"
ZIP="Sample_Organizer_macOS.zip"
ICNS="app_icon.icns"
ICONSET="app_icon.iconset"

fehler() {
    echo
    echo "[FEHLER] $1"
    echo
    read -r -p "Enter zum Schliessen ..." _ || true
    exit 1
}

echo "============================================"
echo "  Sample Organizer - macOS-App erstellen"
echo "============================================"
echo

if [ "$(uname -s)" != "Darwin" ]; then
    fehler "Dieses Skript baut die macOS-App und laeuft nur auf einem Mac."
fi

echo "[1/5] Suche Python 3 ..."
PY=""
for kandidat in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$kandidat" >/dev/null 2>&1; then
        PY="$kandidat"
        break
    fi
done
if [ -z "$PY" ]; then
    fehler "Python 3 wurde nicht gefunden. Bitte von https://www.python.org/downloads/macos/ installieren."
fi
if ! "$PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
    fehler "Python 3.10 oder neuer wird benoetigt ($("$PY" -V 2>&1))."
fi
echo "      Verwende $("$PY" -V 2>&1)."

echo "[2/5] Richte die Umgebung ein ..."
VPY=".venv/bin/python"
if [ ! -x "$VPY" ]; then
    # Eine uebernommene Windows-Umgebung passt nicht zu macOS.
    if [ -d ".venv" ]; then
        mv ".venv" ".venv_alt" || fehler "Die alte Umgebung konnte nicht verschoben werden."
    fi
    "$PY" -m venv .venv || fehler "Die Umgebung konnte nicht erstellt werden."
fi
if [ ! -x "$VPY" ]; then
    fehler "Die Umgebung ist unvollstaendig. Bitte den Ordner .venv loeschen und erneut starten."
fi

echo "[3/5] Pruefe die benoetigten Pakete ..."
if ! "$VPY" -c "import customtkinter, numpy, soundfile, sounddevice, PIL, mido" >/dev/null 2>&1 \
   || ! "$VPY" -c "import PyInstaller, reportlab, arabic_reshaper, bidi" >/dev/null 2>&1; then
    echo "      Fehlende Pakete werden installiert, das dauert ein paar Minuten ..."
    "$VPY" -m pip install --upgrade pip --quiet \
        || fehler "pip konnte nicht aktualisiert werden. Bitte die Internetverbindung pruefen."
    "$VPY" -m pip install -r requirements.txt --quiet \
        || fehler "Die Installation der Pakete ist fehlgeschlagen. Bitte die Meldungen oben pruefen."
    echo "      Installation abgeschlossen."
else
    echo "      Alle Pakete sind bereits vorhanden."
fi

echo "[4/5] Erzeuge app_icon.icns aus LOGO.png ..."
if [ -f "$ICNS" ]; then
    echo "      app_icon.icns ist bereits vorhanden."
elif ! command -v iconutil >/dev/null 2>&1 || [ ! -f "LOGO.png" ]; then
    echo "      [WARNUNG] iconutil oder LOGO.png fehlt - die App nutzt das Standard-Icon."
else
    rm -rf "$ICONSET"
    mkdir -p "$ICONSET"
    if "$VPY" - "$ICONSET" <<'PYTHON'
import sys
from pathlib import Path
from PIL import Image

ziel = Path(sys.argv[1])
quelle = Image.open("LOGO.png").convert("RGBA")
kante = max(quelle.size)
flaeche = Image.new("RGBA", (kante, kante), (0, 0, 0, 0))
flaeche.paste(
    quelle,
    ((kante - quelle.width) // 2, (kante - quelle.height) // 2),
    quelle,
)
for groesse in (16, 32, 128, 256, 512):
    flaeche.resize((groesse, groesse), Image.Resampling.LANCZOS).save(
        ziel / f"icon_{groesse}x{groesse}.png"
    )
    flaeche.resize((groesse * 2, groesse * 2), Image.Resampling.LANCZOS).save(
        ziel / f"icon_{groesse}x{groesse}@2x.png"
    )
PYTHON
    then
        if iconutil -c icns "$ICONSET" -o "$ICNS"; then
            echo "      Icon erzeugt."
        else
            echo "      [WARNUNG] Das Icon konnte nicht erzeugt werden."
        fi
    else
        echo "      [WARNUNG] Das Icon konnte nicht erzeugt werden."
    fi
    rm -rf "$ICONSET"
fi

echo "[5/5] Baue die eigenstaendige macOS-App ..."
rm -rf "$APP" build
OPTIONEN=(
    --noconfirm
    --clean
    --windowed
    --onedir
    --distpath .
    --name "$TITEL"
    --osx-bundle-identifier com.phitune.sampleorganizer
)
if [ -f "$ICNS" ]; then
    OPTIONEN+=(--icon "$ICNS")
fi
"$VPY" -m PyInstaller \
    "${OPTIONEN[@]}" \
    --add-data "languages.json:." \
    --add-data "LOGO.png:." \
    --add-data "Logo SAMPLE ORGANIZER.png:." \
    --add-data "help_images:help_images" \
    --collect-all customtkinter \
    --collect-all sounddevice \
    --collect-all soundfile \
    --collect-all mido \
    --collect-all reportlab \
    --collect-all arabic_reshaper \
    --collect-all bidi \
    sample_organizer.py
if [ ! -d "$APP" ]; then
    fehler "Der Build ist fehlgeschlagen. Bitte die Meldungen oben pruefen."
fi

# Version und Copyright in die App-Info schreiben.
PLIST="$APP/Contents/Info.plist"
if [ -f "$PLIST" ] && [ -x "/usr/libexec/PlistBuddy" ]; then
    /usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString 1.0.0" "$PLIST" >/dev/null 2>&1 || true
    /usr/libexec/PlistBuddy -c "Set :CFBundleVersion 1" "$PLIST" >/dev/null 2>&1 || true
    /usr/libexec/PlistBuddy -c "Set :NSHumanReadableCopyright PHITUNE, MIT-Lizenz" "$PLIST" >/dev/null 2>&1 || true
fi

# Temporaere PyInstaller-Dateien entfernen; die App bleibt unangetastet.
rm -rf build
rm -f "$TITEL.spec"

echo "      Packe $ZIP ..."
rm -f "$ZIP"
if command -v ditto >/dev/null 2>&1; then
    ditto -c -k --sequesterRsrc --keepParent "$APP" "$ZIP" \
        || echo "      [WARNUNG] Die ZIP konnte nicht erstellt werden."
elif command -v zip >/dev/null 2>&1; then
    zip -qry "$ZIP" "$APP" \
        || echo "      [WARNUNG] Die ZIP konnte nicht erstellt werden."
fi

echo
echo "Fertig: \"$APP\""
[ -f "$ZIP" ] && echo "Archiv: \"$ZIP\" (Weitergabe an andere Macs)"
echo
echo "Die App startet ohne Terminal-Fenster."
echo "Beim ersten Start evtl. Rechtsklick auf die App > Oeffnen."
echo "Falls macOS die App blockiert, hilft einmalig:"
echo "  xattr -dr com.apple.quarantine \"$APP\""
echo
echo "Hinweis: Gebaut wurde fuer $(uname -m)."
echo "Apple Silicon (arm64) und Intel (x86_64) benoetigen je einen eigenen Build."
echo
read -r -p "Enter zum Schliessen ..." _ || true
