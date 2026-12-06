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

1. Open the [latest release](https://github.com/Phitunednb/Sample-Organizer/releases/latest) and download **`Sample_Organizer.exe`** – no account is required.
2. Start it from any folder, including the Desktop; everything is inside this single file.
3. On the first start Windows may show “Windows protected your PC”: click **More info** → **Run anyway**. The first start also takes a few seconds longer, because the file unpacks itself into a temporary folder.

> **Building from source:** `Build_Exe.bat` creates the folder build (`Sample Organizer.exe` plus `_internal` – keep both together), `Build_Exe_Einzeln.bat` creates the single file in `Einzeln\`.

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

1. Öffne das [neueste Release](https://github.com/Phitunednb/Sample-Organizer/releases/latest) und lade **`Sample_Organizer.exe`** herunter – ohne Konto.
2. Starte sie aus jedem Ordner, auch vom Desktop; alles steckt in dieser einen Datei.
3. Beim ersten Start kann „Windows hat den PC geschützt“ erscheinen: **Weitere Informationen** → **Trotzdem ausführen**. Der erste Start dauert außerdem ein paar Sekunden länger, weil sich die Datei in einen Temp-Ordner entpackt.

> **Selbst bauen:** `Build_Exe.bat` erzeugt den Ordner-Build (`Sample Organizer.exe` mit `_internal` – beides zusammen lassen), `Build_Exe_Einzeln.bat` die Einzeldatei in `Einzeln\`.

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
