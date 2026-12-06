<div align="center">

<img src="Logo%20SAMPLE%20ORGANIZER.png" alt="Sample Organizer" width="860">

# Sample Organizer v1.0

[![Downloads](https://img.shields.io/github/downloads/Phitunednb/Sample-Organizer/total?style=for-the-badge&label=Downloads&color=brightgreen)](https://github.com/Phitunednb/Sample-Organizer/releases)

**Sample Organizer – an idea by PHITUNE, written and programmed with FreeBuff and Gemini 4 Hydrogen. Available worldwide for free.**

[Download for Windows](https://github.com/Phitunednb/Sample-Organizer/releases/latest) · [Documentation](#documentation) · [Report an issue](https://github.com/Phitunednb/Sample-Organizer/issues)

</div>

---

## What is Sample Organizer?

Sample Organizer is a portable Windows app for musicians, producers and sound designers. It analyses WAV and AIFF samples acoustically, recognises instruments and genres, and builds a clean, DAW-friendly folder structure – completely offline and without installation.

![Sample Organizer main window](help_images/help_main.png)

## Features

- **100% offline & portable** – no installation, no account, no cloud, no uploads.
- **30 languages** with an illustrated, built-in user manual.
- **Smart audio analysis** for `.wav` and `.aiff` with an adjustable one-shot/loop threshold in seconds.
- **Main genre and subgenre detection**, also from parent sample-pack folder names.
- **Specialised instrument sorting**: Rides, Cymbals, Toms, Congas, Percussions, Open Hats, Closed Hats, Hats, DrumFills, Riser, Granular, Vocals, Buildups, Bass-Loops and more.
- **Synthesizer presets** including custom file extensions, plus **MIDI patterns**.
- **Integrated mini audio player** – double-click or press Space to preview.
- **Reset button (“R”)** – double-click to restore the start state.
- **Multilingual PDF export** of the preview list as `Folder list - <Packname>.pdf`.
- **Copy or move** files, sort the rest later, and assign target folders manually.

<div align="center">
<img src="help_images/help_options.png" alt="Options and file-type selection" width="49%">
<img src="help_images/help_table_player.png" alt="Preview table and mini player" width="49%">
</div>

## Download

1. Open the [latest release](https://github.com/Phitunednb/Sample-Organizer/releases/latest).
2. Download **`Sample_Organizer_Windows.zip`** – no account is required.
3. Extract the ZIP and start **`Sample Organizer.exe`** from the extracted `Sample Organizer` folder.

> **Windows SmartScreen:** On the first start of a self-built `.exe`, Windows may show “Windows protected your PC”. This is normal for unknown programs – click **More info** → **Run anyway**. The analysis runs fully offline.

The ZIP must keep `Sample Organizer.exe` and the `_internal` folder together. Do not move the EXE out of its folder.

> **Why the EXE alone does not start:** the download is a folder build – the EXE loads `python*.dll` from its `_internal` folder, so a copied EXE alone stops with “Failed to load Python DLL”. Copy the whole `Sample Organizer` folder instead, or build the single-file version with `Build_Exe_Einzeln.bat`: it creates one `Sample Organizer.exe` for any folder, including the Desktop (the first start takes a few seconds longer).

### macOS

1. Open the [latest release](https://github.com/Phitunednb/Sample-Organizer/releases/latest) and download **`Sample_Organizer_macOS.zip`** – built automatically by GitHub Actions on macOS.
2. Unzip it and move **`Sample Organizer.app`** to your Applications folder, or start it directly from the unzipped folder.
3. On the first start Apple Gatekeeper may block the app: right-click **`Sample Organizer.app`** → **Open** → **Open** again to confirm. After that it starts normally.

> **Apple Silicon (arm64):** the release ZIP is built on an Apple Silicon runner. On Intel Macs – or if macOS refuses to start the app – build it locally with `./Build_MacOS.command`.

Build it yourself on a Mac:

```bash
chmod +x Build_MacOS.command
./Build_MacOS.command
```

## Documentation

The illustrated manual is built into the app: click **? Help** in the top-right corner. It explains the preview table, the player, target folders and the “Sort remaining” workflow.

## License

MIT License – free to use, modify and share. See [LICENSE](LICENSE).

---

<div align="center">

## Deutsch

<img src="Logo%20SAMPLE%20ORGANIZER.png" alt="Sample Organizer" width="720">

### Sample Organizer v1.0

**Sample Organizer – eine Idee von PHITUNE, getextet und programmiert mit FreeBuff und Gemini 4 Hydrogen. Weltweit kostenlos erhältlich.**

[Für Windows herunterladen](https://github.com/Phitunednb/Sample-Organizer/releases/latest) · [Fehler melden](https://github.com/Phitunednb/Sample-Organizer/issues)

</div>

**Sample Organizer** ist ein portables Windows-Programm für Musiker, Produzenten und Sounddesigner. Es analysiert WAV- und AIFF-Samples akustisch, erkennt Instrumente und Genres und erstellt eine saubere, DAW-freundliche Ordnerstruktur – vollständig offline und ohne Installation.

![Sample Organizer Hauptfenster](help_images/help_main.png)

### Funktionen

- **100 % offline & portabel** – keine Installation, kein Konto, keine Cloud, keine Uploads.
- **30 Sprachen** inklusive bebildertem Benutzerhandbuch.
- **Intelligente Audio-Analyse** für `.wav` / `.aiff` mit einstellbarer One-Shot/Loop-Schwelle in Sekunden.
- **Hauptgenre- und Subgenre-Erkennung**, auch aus übergeordneten Samplepack-Ordnernamen.
- **Spezialisierte Instrumenten-Sortierung**: Rides, Cymbals, Toms, Congas, Percussions, Open Hats, Closed Hats, Hats, DrumFills, Riser, Granular, Vocals, Buildups, Bass-Loops und mehr.
- **Synthesizer-Presets** inklusive eigener Dateiendungen sowie **MIDI-Patterns**.
- **Integrierter Mini-Audio-Player** – Doppelklick oder Leertaste zum Vorhören.
- **Reset-Button („R“)** – per Doppelklick zurück in den Ausgangszustand.
- **Mehrsprachiger PDF-Export** der Vorschauliste als `Ordnerliste - <Packname>.pdf`.
- **Kopieren oder Verschieben**, Rest später sortieren und Zielordner manuell zuweisen.

<div align="center">
<img src="help_images/help_options.png" alt="Optionen und Dateityp-Auswahl" width="49%">
<img src="help_images/help_table_player.png" alt="Vorschau-Tabelle und Mini-Player" width="49%">
</div>

### Download

1. Öffne das [neueste Release](https://github.com/Phitunednb/Sample-Organizer/releases/latest).
2. Lade **`Sample_Organizer_Windows.zip`** herunter – ohne Konto.
3. Entpacke die ZIP und starte **`Sample Organizer.exe`** aus dem entpackten Ordner `Sample Organizer`.

> **Windows SmartScreen:** Beim ersten Start einer selbst erstellten `.exe` kann „Windows hat den PC geschützt“ erscheinen. Das ist bei unbekannten Programmen normal – über **Weitere Informationen** → **Trotzdem ausführen** startest du die App. Die Analyse läuft komplett offline.

Die ZIP muss `Sample Organizer.exe` und den Ordner `_internal` zusammenhalten. Die EXE nicht aus ihrem Ordner herausziehen.

> **Warum die EXE allein nicht startet:** der Download ist ein Ordner-Build – die EXE lädt `python*.dll` aus ihrem Ordner `_internal`. Eine einzeln kopierte EXE bricht deshalb mit „Failed to load Python DLL“ ab. Kopiere den ganzen Ordner `Sample Organizer` – oder baue die Einzeldatei mit `Build_Exe_Einzeln.bat`: dabei entsteht genau eine `Sample Organizer.exe` für jeden Ordner, auch für den Desktop (der erste Start dauert ein paar Sekunden länger).

### macOS

1. Öffne das [neueste Release](https://github.com/Phitunednb/Sample-Organizer/releases/latest) und lade **`Sample_Organizer_macOS.zip`** herunter – automatisch von GitHub Actions auf macOS gebaut.
2. Entpacke die ZIP und verschiebe **`Sample Organizer.app`** in den Ordner „Programme“, oder starte sie direkt aus dem entpackten Ordner.
3. Beim ersten Start blockiert Apple Gatekeeper die App eventuell: Rechtsklick auf **`Sample Organizer.app`** → **Öffnen** → noch einmal **Öffnen**. Danach startet sie normal.

> **Apple Silicon (arm64):** Die Release-ZIP entsteht auf einem Apple-Silicon-Runner. Auf Intel-Macs – oder falls macOS die App nicht startet – baue sie lokal mit `./Build_MacOS.command`.

Selbst bauen auf einem Mac:

```bash
chmod +x Build_MacOS.command
./Build_MacOS.command
```

### Dokumentation

Das bebilderte Handbuch ist direkt in der App enthalten: oben rechts auf **? Hilfe** klicken. Es erklärt Vorschau-Tabelle, Player, Zielordner und den Ablauf „Rest sortieren“.

### Lizenz

MIT-Lizenz – frei nutzbar, veränderbar und teilbar. Siehe [LICENSE](LICENSE).

---

<div align="center">

### Feedback & Ideas / Feedback & Ideen

Verbesserungsvorschläge, neue Genre-Ideen oder Fehlermeldungen sind jederzeit willkommen – bitte über den Reiter **Issues** auf GitHub einreichen.

Suggestions, new genre ideas or bug reports are always welcome – please use the **Issues** tab on GitHub.

</div>
