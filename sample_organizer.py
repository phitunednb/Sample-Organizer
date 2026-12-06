#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sample Organizer
================

Ein eigenständiges Windows-Programm, das WAV- und AIFF-Samples akustisch
analysiert und in eine saubere Ordnerstruktur sortiert.

* One-Shots (kuerzer als die Grenze, ohne "loop" im Namen) -> One-Shots/...
* Loops (ab der Grenze oder mit "loop"/"bpm" im Namen)     -> Loops/...

Die Grenze ist im Optionen-Menue einstellbar (Standard 1,8 s) und wird in
config.json gespeichert.

Die Analyse laeuft vollstaendig offline: keine Internetverbindung, keine
Uploads, keine Cloud. Es wird nur gelesen, was auf dem Datentraeger liegt.

Start:  python sample_organizer.py   (oder einfach Start.bat doppelklicken)
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import queue
import re
import shutil
import sys
import tempfile
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

try:
    import numpy as np
except ImportError:
    sys.stderr.write(
        "Das Paket 'numpy' fehlt.\n"
        "Bitte Start.bat doppelklicken - sie installiert alles automatisch.\n"
    )
    raise SystemExit(1)

try:
    import customtkinter as ctk
    import tkinter as tk
    from tkinter import filedialog, font as tkfont, messagebox, ttk
except ImportError as fehler:
    sys.stderr.write(
        "Es fehlt ein Paket fuer die Oberflaeche (%s).\n"
        "Bitte Start.bat doppelklicken - sie installiert alles automatisch.\n" % fehler
    )
    raise SystemExit(1)

try:
    import soundfile as sf
except Exception:
    sf = None

try:
    import sounddevice as sd
except Exception:
    sd = None

try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    Image = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Einstellungen
# ---------------------------------------------------------------------------

PROGRAMM_NAME = "Sample Organizer"

LOGO_DATEI = "Logo SAMPLE ORGANIZER.png"
LOGO_MAX_BREITE = 640
LOGO_MAX_HOEHE = 120

ICON_DATEI = "LOGO.png"
ICON_GROESSE = 256

# Hauptfenster: kompakte Startgroesse, zentriert und ohne Ueberlauf
FENSTER_BREITE = 1020
FENSTER_HOEHE = 780
FENSTER_RAND_HOEHE = 48      # Titelzeile, Rahmen und Taskleisten-Luft
FENSTER_UEBER_MITTE = 20     # Start etwas oberhalb der Bildschirmmitte

HILFE_BILDER = "help_images"
HILFE_LOGO = "Logo SAMPLE ORGANIZER.png"
HILFE_LOGO_BREITE = 380
HILFE_BREITE = 880
HILFE_HOEHE = 720
HILFE_BILD_BREITE = 680
HILFE_TEXT_BREITE = 850

# Zentrale Knopf-Styles: Silber (Standard) und Gold (Bereit/Aktiv)
STIL_SILBER = {
    "fg_color": "#CFD3DA",
    "hover_color": "#E3E6EC",
    "border_color": "#F2F4F8",
    "text_color": "#111114",
    "border_width": 1,
}
STIL_GOLD = {
    "fg_color": "#D4AF37",
    "hover_color": "#E6C34A",
    "border_color": "#F5DC82",
    "text_color": "#111114",
    "border_width": 1,
}

STIL_OPTION_KREIS = {
    "fg_color": "#CFD3DA",
    "hover_color": "#E3E6EC",
    "border_color": "#8A8F99",
    "text_color": "#E6E8EC",
}
STIL_OPTION_KASTEN = {
    "fg_color": "#CFD3DA",
    "hover_color": "#E3E6EC",
    "border_color": "#8A8F99",
    "checkmark_color": "#111114",
    "text_color": "#E6E8EC",
}
STIL_OPTION_AUSWAHL = {
    "fg_color": "#CFD3DA",
    "button_color": "#B8BEC9",
    "button_hover_color": "#E3E6EC",
    "text_color": "#111114",
    "text_color_disabled": "#4A4D55",
    "dropdown_fg_color": "#131317",
    "dropdown_hover_color": "#2B2B33",
    "dropdown_text_color": "#E7E9EE",
}

# Vorschau-Tabelle: rechte Spalte fest, innere Spalten proportional
TABELLE_KOPF_PLATZ = 24        # Innenabstand fuer Ueberschrift und Mindestbreite
TABELLE_DAUER_PLATZ = 24       # Innenabstand der festen Samplelaenge (wie zuvor)
TABELLE_BEHALTEN_BREITE = 28    # Checkbox-Spalte: fest und direkt am linken Rand
TABELLE_DAUER_BREITE = 135     # Startbreite der Spalte "Samplelaenge"
TABELLE_DAUER_WERT = "000.0000 s"   # breitester Wert der Spalte "Samplelaenge"
TABELLE_MINDEST = {
    "behalten": TABELLE_BEHALTEN_BREITE,
    "dateiname": 200,
    "zielordner": 145,
    "genre": 105,
}
# Startbreiten der Vorschau (wie im Handbuchbild): Dateiname breit,
# danach Zielordner, Genre und die feste Samplelaenge. Jede Spalte laesst
# sich weiterhin bis zur Mindestbreite ziehen.
TABELLE_START = {
    "behalten": TABELLE_BEHALTEN_BREITE,
    "dateiname": 475,
    "zielordner": 163,
    "genre": 165,
}
TABELLE_SPALTEN = (
    ("behalten", "spalte_behalten"),
    ("dateiname", "spalte_name"),
    ("zielordner", "spalte_ziel"),
    ("genre", "spalte_genre"),
    ("dauer", "spalte_dauer"),
)
# Die PDF-Vorschau zeigt nur die inhaltlichen Spalten.
PDF_SPALTEN = (
    ("dateiname", "spalte_name"),
    ("zielordner", "spalte_ziel"),
    ("genre", "spalte_genre"),
    ("dauer", "spalte_dauer"),
)

QUELL_ENDUNGEN = {".wav", ".wave", ".aif", ".aiff", ".aifc"}

LOOP_AB_SEKUNDEN = 1.8
LOOP_AB_STANDARD = 1.8
LOOP_AB_SCHLUESSEL = "loop_ab_sekunden"
MAX_ANALYSE_SEKUNDEN = 15.0
HELL_AB_HZ = 2200.0

ORDNER_ONESHOTS = "One-Shots"
ORDNER_LOOPS = "Loops"
ORDNER_BUILDUPS = "Buildups"
ORDNER_DRUMKITS = "Drum-Kits"

# Kit-Namen: Bezugswort(e) direkt vor "_KIT". Pack-Codes, Marken und
# generische Bezeichnungen beenden den Namen. So wird aus
# "I_FEEL_IT_KIT" nicht "IT_KIT" und "CHARGE Drum Kit" kein DRUM_KIT.
_KIT_MAX_TEILE = 6
_KIT_STOPP = frozenset((
    "kulture", "charge", "noise", "masters", "siik", "sounds", "sample",
    "pack", "loopcloud", "loopmasters", "bhk", "isr", "thick", "prime",
    "sonic", "academy", "signuppack", "onezero", "dbs", "edm", "midi",
    "nm", "pb2", "dnb", "dfdnb", "dfdnb1", "dfdnb2", "dfds01", "nds01",
    "juds01", "dnbds01", "lds01", "ritj1", "ac13", "alch", "ag",
    "ndrum1", "dnb1", "judnb1",
))
_KIT_GENERISCH = frozenset((
    "build", "buildup", "buildups", "up", "ups", "fill", "fills",
    "drum", "drums", "vocal", "vocals", "construction", "full", "drop",
    "top", "stem", "stems", "loop", "loops", "oneshot", "one", "shot",
    "shots", "perc", "percussion", "bass", "kick", "kicks", "snare",
    "snares", "hat", "hats", "clap", "claps", "ride", "rides", "cymbal",
    "cymbals", "tom", "toms", "conga", "congas", "fx", "sfx", "riser",
    "risers", "atmo", "atmos", "atmosphere", "texture", "impact",
    "break", "breaks", "groove", "beat", "beats", "open", "closed",
    "mini", "sustain", "sustained", "shuffle", "toploop", "noise", "tamb",
    "tambourine", "shaker", "ks", "cym", "crash", "crashes", "splash",
    "china", "rim", "rimshot", "sidestick", "tomtom", "hihat", "hihats",
    "openhat", "closedhat", "bg", "only",
))
_KIT_DRUMMASCHINEN = frozenset((
    "808", "909", "707", "727", "606", "505", "626", "303", "101", "106",
    "110",
))

KATEGORIEN_ONESHOTS = [
    "Kicks",
    "Snares",
    "Claps",
    "Open Hats",
    "Closed Hats",
    "Hats",
    "Rides",
    "Cymbals",
    "Toms",
    "Congas",
    "DrumFills",
    "Synth_Fills",
    "Arps",
    "Buildups",
    "Riser",
    "Granular",
    "Percussions",
    "Bass",
    "Bass-Loops",
    "Synth_Keys",
    "Vocals",
    "FX",
]

KATEGORIEN_LOOPS = [
    "Granular",
    "Drum-Loops",
    "DrumFills",
    "Synth_Fills",
    "Arps",
    "Bass-Loops",
    "Melody_Synth-Loops",
    "Vocals",
    "FX_Atmosphere",
]

FALLBACK_ONESHOT = "Sonstige"
FALLBACK_LOOP = "Sonstige"

# Noten / Grundton: Ziel-Unterordner und Auswahl im Options-Panel
NOTEN = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTE_OHNE_TONART = "Ohne_Tonart"
NOTE_MODUS_TONAL = "Nur tonale Sounds (Bass, Synth, Pads, Loops) & Dateinamen"
NOTE_MODUS_ALLE = "Alle Dateien (inkl. Kicks, Snares & Drums)"
NOTE_MODI = [NOTE_MODUS_TONAL, NOTE_MODUS_ALLE]

# Nur diese Kategorien werden bei Option A akustisch auf den Grundton geprueft.
TONALE_KATEGORIEN = {
    "Bass",
    "Bass-Loops",
    "Synth_Keys",
    "Pads_Atmosphere",
    "Bass-Loops",
    "Melody_Synth-Loops",
}

# MIDI-Patterns: Ordner, Kategorien und Tonarten
ORDNER_MIDI = "MIDI"
MIDI_ENDUNGEN = {".mid", ".midi"}
MIDI_DRUM_KATEGORIE = "Drum_Patterns"
MIDI_KATEGORIEN: Dict[str, Sequence[str]] = {
    "Bass_Reese_MIDIs": ("bass", "ba", "reese", "sub", "808", "foghorn", "wobble"),
    "Melody_Lead_Chords": (
        "ld", "lead", "melody", "chord", "pad", "arp", "pluck", "synth", "keys"
    ),
    "Drum_Patterns": ("drum", "beat", "kick", "snare", "hat", "perc", "break", "groove"),
}
# Nur diese MIDI-Kategorien sind bei Option A tonal; dynamische Ordner zaehlen mit.
MIDI_TONALE_KATEGORIEN = {"Bass_Reese_MIDIs", "Melody_Lead_Chords"}

_NOTE_INDEX = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
_NOTE_TOKEN = re.compile(
    r"^([a-gA-G])([#b]?)(-?\d)?(major|minor|maj|min|dur|moll|m)?$",
    re.IGNORECASE,
)

# Hauptordner: Modus 1 ohne, Modus 2 Genres automatisch, Modus 3 eigene Ordner
HAUPTORDNER_DATEI = "config.json"
HAUPTORDNER_SCHLUESSEL = "eigene_hauptordner"
HAUPTORDNER_FALLBACK = "00_Allgemein"
HAUPTORDNER_KEINE = 0
HAUPTORDNER_AUTO = 1
HAUPTORDNER_EIGENE = 2
HAUPTORDNER_MODI = [
    "Keine Genre-Hauptordner (Direkt nach One-Shots, Loops, Presets, MIDI sortieren)",
    "Genres / Hauptordner automatisch aus Quellordnern erkennen (Alle Musikstile)",
    "Eigene Hauptordner festlegen (Benutzerdefiniert)",
]
HAUPTORDNER_BEISPIEL = "Dancefloor, Jump-Up, Jungle, Neuro, Tech-Step"
HAUPTORDNER_MINDESTPUNKTE = 2.0
HAUPTORDNER_ANZEIGE_ALLGEMEIN = "Allgemein"
HAUPTORDNER_MODUS_SCHLUESSEL = "hauptordner_modus"

# Bekannte Musikgenres: laengere/spezifischere Begriffe gewinnen
GENRE_BEGRIFFE: Dict[str, Sequence[str]] = {
    "Tech-House": ("tech house", "techhouse"),
    "Deep-House": ("deep house", "deephouse"),
    "Progressive-House": ("progressive house", "proghouse"),
    "House": ("house",),
    "Techno": ("techno", "schranz"),
    "Trance": ("trance", "psytrance", "uplifting"),
    "Hardstyle": ("hardstyle", "rawstyle"),
    "Jump-Up": ("jump up", "jumpup", "foghorn"),
    "Neuro": ("neuro", "neurofunk", "neurohop"),
    "Jungle": ("jungle", "junglist", "ragga"),
    "Tech-Step": ("tech step", "techstep"),
    "DnB": (
        "drum and bass",
        "drum n bass",
        "drum bass",
        "drumnbass",
        "drumandbass",
        "dnb",
    ),
    "Dubstep": ("dubstep", "riddim", "brostep"),
    "Trap": ("trap",),
    "Hip-Hop": ("hip hop", "hiphop", "rap", "boombap"),
    "Lo-Fi": ("lo fi", "lofi", "chillhop"),
    "Pop": ("pop",),
    "Rock": ("rock", "metal", "punk", "indie"),
    "Cinematic": ("cinematic", "orchestral", "trailer", "filmscore", "score"),
    "Ambient": ("ambient", "drone"),
}

# Subgenre / Stilrichtung je Hauptgenre: laengere/spezifischere Begriffe gewinnen
SUBGENRE_BEGRIFFE: Dict[str, Dict[str, Sequence[str]]] = {
    "DnB": {
        "Dancefloor": ("dancefloor", "dance floor"),
        "Neurofunk": ("neurofunk", "neuro", "neurohop"),
        "Liquid": ("liquid", "liquicity"),
        "Jump Up": ("jump up", "jumpup", "foghorn"),
        "Rollers": ("rollers", "roller"),
        "Jungle": ("jungle", "junglist", "ragga"),
        "Deep DnB": ("deep dnb", "deep drum"),
        "Minimal DnB": ("minimal dnb", "minimal drum"),
        "Halftime": ("halftime", "half time"),
        "Tech-Step": ("tech step", "techstep"),
    },
    "Techno": {
        "Peak Time": ("peak time", "peaktime"),
        "Melodic": ("melodic",),
        "Acid": ("acid", "303"),
        "Hard Techno": ("hard techno", "hardtechno", "schranz"),
        "Industrial": ("industrial",),
        "Minimal": ("minimal",),
        "Detroit": ("detroit",),
    },
    "House": {
        "Tech House": ("tech house", "techhouse"),
        "Deep House": ("deep house", "deephouse"),
        "Progressive": ("progressive house", "proghouse", "progressive"),
        "Bass House": ("bass house", "basshouse"),
        "Afro House": ("afro house", "afrohouse"),
        "Minimal": ("minimal house", "minimal"),
        "Soulful": ("soulful",),
        "Electro": ("electro house",),
    },
    "Trance": {
        "Psytrance": ("psytrance", "psy trance", "psy"),
        "Uplifting": ("uplifting",),
        "Progressive": ("progressive trance", "progressive"),
        "Tech Trance": ("tech trance", "techtrance"),
        "Vocal": ("vocal trance", "vocal"),
        "Hard Trance": ("hard trance", "hardtrance"),
    },
    "Dubstep": {
        "Riddim": ("riddim",),
        "Brostep": ("brostep",),
        "Melodic Dubstep": ("melodic dubstep", "melodic"),
        "Deep Dubstep": ("deep dubstep", "deep"),
        "Colour Bass": ("colour bass", "color bass"),
    },
    "Trap": {
        "Hybrid": ("hybrid",),
        "Dark Trap": ("dark trap", "dark"),
        "EDM Trap": ("edm trap", "edm"),
        "Drill": ("drill",),
    },
    "Hip-Hop": {
        "Boom Bap": ("boom bap", "boombap"),
        "Trap": ("trap",),
        "Drill": ("drill",),
        "Lo-Fi": ("lo fi", "lofi", "chillhop"),
    },
    "Hardstyle": {
        "Rawstyle": ("rawstyle", "raw style"),
        "Euphoric": ("euphoric",),
        "Hardcore": ("hardcore", "hard core"),
        "Uptempo": ("uptempo", "up tempo"),
    },
    "Ambient": {
        "Drone": ("drone",),
        "Dark Ambient": ("dark ambient", "dark"),
    },
}

# Als Hauptgenre erkannte Stilrichtungen, die als Subgenre eines Hauptgenres zaehlen
GENRE_FAMILIE: Dict[str, str] = {
    "Tech-House": "House",
    "Deep-House": "House",
    "Progressive-House": "House",
    "Jump-Up": "DnB",
    "Neuro": "DnB",
    "Jungle": "DnB",
    "Tech-Step": "DnB",
}

# Kanonische Subgenre-Anzeige fuer bereits als Hauptgenre erkannte Stilrichtungen
GENRE_SUBGENRE: Dict[str, str] = {
    "Tech-House": "Tech House",
    "Deep-House": "Deep House",
    "Progressive-House": "Progressive",
    "Jump-Up": "Jump Up",
    "Neuro": "Neurofunk",
    "Jungle": "Jungle",
    "Tech-Step": "Tech-Step",
}

# Akustische Beschreibungen fuer eigene Hauptordner (Audio-Analyse)
AKUSTIK_SYNONYME: Dict[str, Sequence[str]] = {
    "hell": ("hell", "bright", "light", "brillant"),
    "dunkel": ("dunkel", "dark", "moody", "finster"),
    "loop": ("loop", "loops"),
    "oneshot": ("oneshot", "one shot", "oneshots"),
    "tonal": ("tonal", "melodic", "melodisch"),
    "percussive": ("percussive", "perkussiv", "drum", "drums"),
}


# ---------------------------------------------------------------------------
# Synthesizer-Presets: Formate und Kategorien
# ---------------------------------------------------------------------------

ORDNER_PRESETS = "Synth Presets"
PRESET_FALLBACK = "Allgemein"
PRESET_MINDESTPUNKTE = 2.0

# Zuordnung Preset-Endung -> Synthesizer-Ordner
PRESET_SYNTHS: Dict[str, str] = {
    ".serum": "Serum_2",
    ".serumpreset": "Serum Presets",
    ".vital": "Vital Presets",
    ".nmsv": "Massive",
    ".nksf": "Native_Instruments_NKS",
    ".phaseplant": "Phase_Plant",
    ".spf": "Spire",
    ".sbf": "Spire",
    ".h2p": "u-he_Synths",
    ".pgtx": "Arturia_Pigments",
    ".vstpreset": "VST_Presets",
}

# Weitere gaengige Preset-Formate: Synthesizer kommt aus dem Ordnerpfad
PRESET_ENDUNGEN = set(PRESET_SYNTHS) | {
    ".fxp",
    ".fxb",
    ".dune3p",
    ".ana2",
    ".sxt",
    ".omnisphere",
    ".nki",
    ".kontakt",
    ".aupreset",
    ".tfx",
}

# Zusaetzliche, selbst eingetragene Preset-Endungen (config.json)
PRESET_ENDUNGEN_ZUSATZ_SCHLUESSEL = "zusatz_preset_endungen"
PRESET_ENDUNGEN_ZUSATZ = set()

SAMPLE_ENDUNGEN = {
    ".wav", ".wave", ".aif", ".aiff", ".aifc", ".mp3", ".flac", ".ogg", ".m4a",
}
BILD_ENDUNGEN = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".svg",
    ".ico", ".psd", ".icns",
}
TEXT_ENDUNGEN = {
    ".txt", ".md", ".pdf", ".rtf", ".doc", ".docx", ".html", ".htm", ".csv",
    ".log", ".nfo", ".chm",
}
SYSTEM_ENDUNGEN = {
    ".dll", ".exe", ".sys", ".ini", ".cfg", ".dat", ".db", ".lnk", ".bak",
    ".tmp", ".json", ".jsonc", ".xml", ".msi", ".cur", ".plist", ".ds_store",
}

PRESET_KATEGORIEN: Dict[str, Sequence[str]] = {
    "Bass_Reese_Sub": (
        "ba", "bass", "bassline", "reese", "sub", "subbass", "808", "foghorn",
        "wobble", "growl",
    ),
    "Leads_Synths": ("ld", "lead", "sy", "synth", "stab", "chord"),
    "Pads_Atmosphere": ("pd", "pad", "atmos", "atmosphere", "drone", "texture"),
    "Plucks_Arps": ("pl", "pluck", "arp", "seq", "sequence"),
    "FX_Riser_Impacts": ("fx", "riser", "sweep", "impact", "downlifter", "siren"),
    "Drums_Percussion": ("kick", "snare", "hat", "perc", "drum"),
}

# System-/Ressourcen-Ordner in Synth-Packs: dort liegen keine Presets
PRESET_SYSTEMORDNER = {
    "tables", "wavetables", "wavetable", "noises", "lfo shapes", "lfo",
    "shapes", "skins", "skin", "samples", "sample", "resources", "resource",
}

# Ordner, die als Preset-Sammlung gelten
PRESET_PRESETWOERTER = {"presets", "preset", "patches", "patch"}

# Allgemeine Ordnernamen ohne Aussage fuer eine Kategorie
PRESET_ALLGEMEIN = {
    "presets", "preset", "patches", "patch", "banks", "bank", "user", "users",
    "factory", "init", "default", "defaults", "sounds", "sound",
    "my presets", "third party", "downloads", "download", "documents",
    "desktop", "music", "packs", "pack", "vst", "vsts", "plugins", "plugin",
    "serum", "serum 2", "vital", "massive", "spire", "phase plant",
    "phaseplant", "u he", "uhe", "arturia", "native instruments", "kontakt",
    "omnisphere", "pigments", "sylenth1", "sylenth", "dune 2", "dune 3",
    "ana 2", "surge xt",
}

# Dasselbe fuer die automatische Synthesizer-Erkennung (Synth-Namen erlaubt)
PRESET_SYNTH_ALLGEMEIN = PRESET_ALLGEMEIN - {
    "serum", "serum 2", "vital", "massive", "spire", "phase plant",
    "phaseplant", "u he", "uhe", "arturia", "native instruments", "kontakt",
    "omnisphere", "pigments", "sylenth1", "sylenth", "dune 2", "dune 3",
    "ana 2", "surge xt",
}

ORDNER_FUELLWOERTER = {"fx", "sfx", "preset", "presets", "patch", "patches"}
ORDNER_ABKUERZUNGEN = {"fx", "sfx", "ba", "ld", "sy", "pd", "pl", "seq", "arp"}


# ---------------------------------------------------------------------------
# Schlüsselwörter aus Datei- und Ordnernamen
# ---------------------------------------------------------------------------

SCHLUESSELWORTE_ONESHOTS: Dict[str, Sequence[str]] = {
    "Kicks": (
        "kick", "kicks", "bd", "bassdrum", "kickdrum", "kik", "kck",
        "subkick", "808", "doom",
    ),
    "Snares": (
        "snare", "snares", "snr", "rimshot", "rim", "sidestick", "brush",
        "brushes",
    ),
    "Claps": ("clap", "claps", "clp", "snap", "snaps", "handclap"),
    "Open Hats": (
        "openhat", "openhats", "openhihat", "openhihats", "openhighhat",
        "openhighhats", "pedalhat", "hatopen",
    ),
    "Closed Hats": (
        "closedhat", "closedhats", "closedhihat", "closedhihats",
        "closedhighhat", "closedhighhats", "hatclosed",
    ),
    "Hats": (
        "hat", "hats", "hihat", "hihats", "highhat", "highhats", "hh",
    ),
    "Rides": ("ride", "rides", "bellride", "pingride", "ridebell"),
    "Cymbals": ("crash", "crashes", "splash", "china", "revcymbal"),
    "Toms": (
        "tom", "toms", "floortom", "racktom", "lowtom", "midtom", "hitom",
        "tomtom",
    ),
    "Congas": ("conga", "congas", "quinto", "tumba"),
    "DrumFills": ("drumfill", "drumfills"),
    "Synth_Fills": (
        "synthfill", "synthfills", "synth_fill", "synth_fills",
    ),
    "Arps": (
        "arp", "arps", "arpeggio", "arpeggios", "arpeggiated",
        "arpeggiator",
    ),
    "Buildups": ("buildup", "buildups"),
    "Riser": ("riser", "risers"),
    "Granular": ("granular", "granulars"),
    "Percussions": (
        "perc", "percs", "percussion", "percussions", "shaker", "shakers", "tambourine",
        "tamb", "bongo", "bongos", "cowbell", "cowbells", "clave", "claves",
        "woodblock", "woodblocks", "triangle", "triangles", "rimshot",
        "rimshots", "block", "blocks", "bell", "bells", "chime", "chimes",
        "gong", "gongs",
    ),
    "Bass": (
        "bass", "sub", "subbass", "bassline", "reese", "wobble", "growl",
        "lowbass",
    ),
    "Bass-Loops": ("bassloop", "bassloops"),
    "Synth_Keys": (
        "synth", "keys", "key", "piano", "rhodes", "wurly", "organ", "pad",
        "pads", "pluck", "plucks", "arp", "arpeggio", "chord", "chords",
        "stab", "stabs", "lead", "melody", "mello", "supersaw", "saw",
        "sine", "brass", "strings", "string", "ep", "mallet", "marimba",
        "flute",
    ),
    "Vocals": (
        "vox", "vocal", "vocals", "acap", "acapella", "voice", "choir",
        "sing", "singer", "ahh", "ooh", "hey", "spoken", "rap", "chop",
        "chops", "breath",
    ),
    "FX": (
        "fx", "sfx", "downlifter", "uplifter", "uplift", "sweep",
        "whoosh", "zap", "laser", "glitch", "noise", "texture", "atmo",
        "atmos", "ambient", "drone", "field", "foley", "reverse", "vinyl",
        "scratch", "stop", "impact",
    ),
}

SCHLUESSELWORTE_LOOPS: Dict[str, Sequence[str]] = {
    "Drum-Loops": (
        "drum", "drums", "break", "breaks", "breakbeat", "beat", "beats",
        "groove", "perc", "percussion", "top", "hihat", "hats", "hat",
        "kick", "snare", "clap", "shaker", "tambourine", "tom", "toms",
        "dnb", "funk", "afro", "boombap",
    ),
    "Bass-Loops": (
        "bass", "bassline", "sub", "reese", "wobble", "growl", "808",
        "bassloop", "bassloops",
    ),
    "Melody_Synth-Loops": (
        "synth", "lead", "melody", "mello", "arp", "arpeggio", "chord",
        "chords", "pad", "pads", "pluck", "keys", "piano", "rhodes",
        "organ", "guitar", "strings", "string", "stab", "saw",
    ),
    "Vocals": (
        "vocal", "vocals", "vox", "acap", "acapella", "chop", "chops",
        "voice", "choir", "sing", "singer", "spoken",
    ),
    "DrumFills": ("drumfill", "drumfills"),
    "Synth_Fills": ("synthfill", "synthfills"),
    "Arps": ("arp", "arps", "arpeggio", "arpeggios", "arpeggiated"),
    "Granular": ("granular", "granulars"),
    "FX_Atmosphere": (
        "fx", "sfx", "riser", "downlifter", "uplifter", "uplift", "sweep",
        "whoosh", "texture", "textures", "atmo", "atmos", "atmosphere",
        "ambient", "drone", "noise", "field", "rain", "wind", "space",
        "glitch", "vinyl", "reverse", "impact", "foley",
    ),
}


# ---------------------------------------------------------------------------
# Eindeutige Instrumentnamen bestimmen bei Loops die Kategorie
# ---------------------------------------------------------------------------

# Nur der Dateiname zaehlt, nicht der Quellordner. Genre-Woerter wie
# "dnb" oder "funk" sind bewusst nicht dabei; sie wuerden z. B. einen
# Bass-Loop faelschlich zu den Drum-Loops machen.
LOOP_NAMENSKATEGORIEN: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    (
        "Vocals",
        (
            "vocal", "vocals", "vox", "acap", "acapella", "voice",
            "choir", "sing", "singer", "spoken", "rap",
        ),
    ),
    (
        "Drum-Loops",
        (
            "drum", "drums", "break", "breaks", "breakbeat", "beat",
            "beats", "groove", "top", "hihat", "hihats", "hat", "hats",
            "hh", "kick", "kicks", "snare", "snares", "clap", "claps",
            "shaker", "shakers", "tambourine", "tamb", "tom", "toms",
            "ride", "rides", "cymbal", "cymbals", "perc", "percs",
            "percussion", "rim", "rimshot", "rimshots", "sidestick",
            "conga", "congas", "drumfill", "drumfills",
        ),
    ),
    (
        "Bass-Loops",
        (
            "bass", "basses", "bassline", "basslines", "sub", "subbass",
            "reese", "wobble", "growl", "808", "bassloop", "bassloops",
        ),
    ),
    (
        "FX_Atmosphere",
        (
            "fx", "sfx", "riser", "risers", "downlifter", "downlifters",
            "uplifter", "uplift", "sweep", "sweeps", "whoosh", "texture",
            "textures", "atmo", "atmos", "atmosphere", "ambient",
            "drone", "drones", "noise", "field", "rain", "wind", "space",
            "glitch", "vinyl", "scratch", "reverse", "impact", "foley",
        ),
    ),
    (
        "Melody_Synth-Loops",
        (
            "synth", "synths", "lead", "leads", "melody", "mello", "arp",
            "arpeggio", "chord", "chords", "pad", "pads", "pluck",
            "plucks", "keys", "piano", "rhodes", "wurly", "organ",
            "guitar", "strings", "string", "stab", "stabs", "saw",
            "supersaw", "sine", "brass", "mallet", "marimba", "flute",
        ),
    ),
)


# ---------------------------------------------------------------------------
# Audio einlesen (soundfile, sonst ein eigener WAV-/AIFF-Leser)
# ---------------------------------------------------------------------------


def _extended_zu_float(rohdaten: bytes) -> float:
    """Wandelt die 80-Bit-Gleitkommazahl (IEEE 754 extended) einer AIFF-Datei um."""
    if len(rohdaten) < 10:
        return 0.0
    exponent = ((rohdaten[0] & 0x7F) << 8) | rohdaten[1]
    mantisse = int.from_bytes(rohdaten[2:10], "big")
    if exponent == 0 and mantisse == 0:
        return 0.0
    wert = (mantisse / float(1 << 63)) * (2.0 ** (exponent - 16383))
    return -wert if (rohdaten[0] & 0x80) else wert


def _pcm_zu_float(
    rohdaten: bytes,
    breite: int,
    klein: bool,
    acht_bit_vorzeichenlos: bool = True,
) -> np.ndarray:
    """Wandelt rohe PCM-Bytes in ein float32-Array (-1.0 ... 1.0)."""
    if breite <= 0:
        return np.zeros(0, dtype=np.float32)

    if breite == 1:
        roh = np.frombuffer(rohdaten, dtype=np.uint8)
        if acht_bit_vorzeichenlos:
            return (roh.astype(np.float32) / 128.0) - 1.0
        return roh.astype(np.int8).astype(np.float32) / 128.0

    if breite == 2:
        nutzbar = len(rohdaten) // 2 * 2
        typ = "<i2" if klein else ">i2"
        return np.frombuffer(rohdaten[:nutzbar], dtype=typ).astype(np.float32) / 32768.0

    if breite == 3:
        nutzbar = len(rohdaten) // 3 * 3
        roh = np.frombuffer(rohdaten[:nutzbar], dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        if klein:
            zusammen = roh[:, 0] | (roh[:, 1] << 8) | (roh[:, 2] << 16)
        else:
            zusammen = roh[:, 2] | (roh[:, 1] << 8) | (roh[:, 0] << 16)
        zusammen = np.where(zusammen >= (1 << 23), zusammen - (1 << 24), zusammen)
        return zusammen.astype(np.float32) / float(1 << 23)

    if breite == 4:
        nutzbar = len(rohdaten) // 4 * 4
        typ = "<i4" if klein else ">i4"
        return np.frombuffer(rohdaten[:nutzbar], dtype=typ).astype(np.float32) / 2147483648.0

    raise ValueError("PCM-Aufloesung von %d Bit wird nicht unterstuetzt" % (breite * 8))


def _zu_mono(roh: np.ndarray, kanaele: int) -> np.ndarray:
    """Fasst mehrere Kanaele zu einem Monosignal zusammen."""
    if kanaele > 1 and roh.size:
        nutzbar = (roh.size // kanaele) * kanaele
        roh = roh[:nutzbar].reshape(-1, kanaele).mean(axis=1)
    return np.ascontiguousarray(np.asarray(roh, dtype=np.float32))


def _lade_wav(pfad: Path) -> Tuple[np.ndarray, int, int]:
    with open(pfad, "rb") as datei:
        kopf = datei.read(12)
        if len(kopf) < 12 or kopf[0:4] not in (b"RIFF", b"RIFX") or kopf[8:12] != b"WAVE":
            raise ValueError("Keine gueltige WAV-Datei")
        klein = kopf[0:4] == b"RIFF"
        endian = "little" if klein else "big"
        fmt = None
        rohdaten = None
        while True:
            kennung_kopf = datei.read(8)
            if len(kennung_kopf) < 8:
                break
            kennung = kennung_kopf[:4]
            laenge = int.from_bytes(kennung_kopf[4:8], endian)
            if kennung == b"fmt ":
                fmt = datei.read(laenge)
            elif kennung == b"data":
                rohdaten = datei.read(laenge)
                break
            else:
                datei.seek(laenge + (laenge % 2), 1)

    if fmt is None or rohdaten is None or len(fmt) < 16:
        raise ValueError("WAV-Datei ist unvollstaendig")

    format_tag = int.from_bytes(fmt[0:2], endian)
    kanaele = int.from_bytes(fmt[2:4], endian)
    rate = int.from_bytes(fmt[4:8], endian)
    bits = int.from_bytes(fmt[14:16], endian)
    if format_tag == 0xFFFE and len(fmt) >= 26:
        format_tag = int.from_bytes(fmt[24:26], endian)

    if format_tag == 3 and bits == 64:
        nutzbar = len(rohdaten) // 8 * 8
        roh = np.frombuffer(rohdaten[:nutzbar], dtype="<f8" if klein else ">f8").astype(np.float32)
    elif format_tag == 3:
        nutzbar = len(rohdaten) // 4 * 4
        roh = np.frombuffer(rohdaten[:nutzbar], dtype="<f4" if klein else ">f4").astype(np.float32)
    elif format_tag == 1:
        roh = _pcm_zu_float(rohdaten, max(1, bits // 8), klein, True)
    else:
        raise ValueError("Nicht unterstuetztes WAV-Format (Tag %d)" % format_tag)

    if kanaele <= 0 or rate <= 0:
        raise ValueError("Ungueltige WAV-Kopfzeilen")
    return _zu_mono(roh, kanaele), rate, kanaele


def _lade_aiff(pfad: Path) -> Tuple[np.ndarray, int, int]:
    with open(pfad, "rb") as datei:
        kopf = datei.read(12)
        if len(kopf) < 12 or kopf[0:4] != b"FORM" or kopf[8:12] not in (b"AIFF", b"AIFC"):
            raise ValueError("Keine gueltige AIFF-Datei")
        comm = None
        rohdaten = None
        while True:
            kennung_kopf = datei.read(8)
            if len(kennung_kopf) < 8:
                break
            kennung = kennung_kopf[:4]
            laenge = int.from_bytes(kennung_kopf[4:8], "big")
            if kennung == b"COMM":
                comm = datei.read(laenge)
            elif kennung == b"SSND":
                kopfdaten = datei.read(min(8, laenge))
                versatz = int.from_bytes(kopfdaten[0:4], "big") if len(kopfdaten) >= 4 else 0
                rest = max(0, laenge - 8 - versatz)
                if versatz:
                    datei.seek(versatz, 1)
                rohdaten = datei.read(rest)
                break
            else:
                datei.seek(laenge + (laenge % 2), 1)

    if comm is None or rohdaten is None or len(comm) < 18:
        raise ValueError("AIFF-Datei ist unvollstaendig")

    kanaele = int.from_bytes(comm[0:2], "big")
    bits = int.from_bytes(comm[6:8], "big")
    rate = int(round(_extended_zu_float(comm[8:18])))
    kompression = comm[18:22] if len(comm) >= 22 else b"NONE"

    if kompression in (b"NONE", b"twos", b"raw "):
        roh = _pcm_zu_float(rohdaten, max(1, bits // 8), False, False)
    elif kompression == b"sowt":
        roh = _pcm_zu_float(rohdaten, max(1, bits // 8), True, False)
    elif kompression in (b"fl32", b"FL32"):
        nutzbar = len(rohdaten) // 4 * 4
        roh = np.frombuffer(rohdaten[:nutzbar], dtype=">f4").astype(np.float32)
    elif kompression in (b"fl64", b"FL64"):
        nutzbar = len(rohdaten) // 8 * 8
        roh = np.frombuffer(rohdaten[:nutzbar], dtype=">f8").astype(np.float32)
    else:
        raise ValueError("Nicht unterstuetztes AIFF-Format (%s)" % kompression.decode("ascii", "replace"))

    if kanaele <= 0 or rate <= 0:
        raise ValueError("Ungueltige AIFF-Kopfzeilen")
    return _zu_mono(roh, kanaele), rate, kanaele


def audio_laden(pfad: Path) -> Tuple[np.ndarray, int, int]:
    """Liest eine Audiodatei als Monosignal. Rueckgabe: (Daten, Abtastrate, Kanaele)."""
    fehler_soundfile = None
    if sf is not None:
        try:
            daten, rate = sf.read(str(pfad), dtype="float32", always_2d=True)
            if daten.size == 0:
                raise ValueError("Datei enthaelt keine Audiodaten")
            kanaele = int(daten.shape[1])
            mono = daten.mean(axis=1) if kanaele > 1 else daten[:, 0]
            return np.ascontiguousarray(mono, dtype=np.float32), int(rate), kanaele
        except Exception as ausnahme:
            fehler_soundfile = ausnahme

    endung = pfad.suffix.lower()
    try:
        if endung in (".aif", ".aiff", ".aifc"):
            return _lade_aiff(pfad)
        return _lade_wav(pfad)
    except Exception as ausnahme:
        if fehler_soundfile is not None:
            raise RuntimeError("%s (soundfile: %s)" % (ausnahme, fehler_soundfile))
        raise


# ---------------------------------------------------------------------------
# Akustische Merkmale
# ---------------------------------------------------------------------------


@dataclass
class Merkmale:
    """Alle akustischen Messwerte einer Audiodatei."""

    dauer: float = 0.0
    abtastrate: int = 0
    kanaele: int = 1
    sub: float = 0.0          # Energieanteil 20-100 Hz
    bass: float = 0.0          # Energieanteil 100-300 Hz
    mittel: float = 0.0        # Energieanteil 300-2000 Hz
    hoehen: float = 0.0        # Energieanteil 4000-16000 Hz
    zentroid: float = 0.0      # Spektraler Schwerpunkt in Hz (hell/dunkel)
    rausch: float = 0.0        # Rauschanteil (spektrale Flachheit)
    tonal: float = 0.0         # Tonale Spitzen im Spektrum
    anschlag: float = 0.0      # Anschlagszeit in Sekunden
    auskling: float = 0.0      # Ausklingzeit in Sekunden
    anschlaege: int = 0        # Anzahl der Transienten
    anschlaege_sek: float = 0.0
    crest: float = 0.0         # Peak-Effektivwert-Verhaeltnis
    periodik: float = 0.0      # Rhythmische Wiederholung (0-1)
    bpm: float = 0.0           # geschaetztes Tempo
    pegel: float = -120.0       # Pegel in dBFS


def _begrenze(wert: float, unten: float = 0.0, oben: float = 1.0) -> float:
    if wert < unten:
        return unten
    if wert > oben:
        return oben
    return wert


def _bandanteil(
    mittleres: np.ndarray,
    freqs: np.ndarray,
    unten: float,
    oben: float,
    gesamt: float,
    nyquist: float,
) -> float:
    oben = min(oben, nyquist)
    if oben <= unten:
        return 0.0
    maske = (freqs >= unten) & (freqs < oben)
    if not bool(maske.any()):
        return 0.0
    return float(mittleres[maske].sum()) / gesamt


def _spektrale_merkmale(mono: np.ndarray, rate: int, merkmale: Merkmale) -> None:
    n_fft = 2048
    hop = 512
    if mono.size < n_fft:
        mono = np.pad(mono, (0, n_fft - mono.size))
    anzahl = 1 + (mono.size - n_fft) // hop
    if anzahl <= 0:
        return

    fenster = (0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n_fft) / n_fft)).astype(np.float32)
    summe = np.zeros(n_fft // 2 + 1, dtype=np.float64)
    gezaehlt = 0

    for blockstart in range(0, anzahl, 512):
        blocklaenge = min(512, anzahl - blockstart)
        beginn = blockstart * hop
        indizes = np.arange(n_fft)[None, :] + beginn + hop * np.arange(blocklaenge)[:, None]
        block = mono[indizes]
        spektrum = np.abs(np.fft.rfft(block * fenster, axis=1))
        summe += (spektrum.astype(np.float64) ** 2).sum(axis=0)
        gezaehlt += blocklaenge

    if gezaehlt == 0:
        return
    mittleres = (summe / gezaehlt).astype(np.float32)
    gesamt = float(mittleres.sum()) + 1e-12
    freqs = np.fft.rfftfreq(n_fft, 1.0 / float(rate))
    nyquist = float(rate) / 2.0

    merkmale.sub = _bandanteil(mittleres, freqs, 20.0, 100.0, gesamt, nyquist)
    merkmale.bass = _bandanteil(mittleres, freqs, 100.0, 300.0, gesamt, nyquist)
    merkmale.mittel = _bandanteil(mittleres, freqs, 300.0, 2000.0, gesamt, nyquist)
    merkmale.hoehen = _bandanteil(mittleres, freqs, 4000.0, 16000.0, gesamt, nyquist)
    merkmale.zentroid = float((mittleres * freqs).sum() / gesamt)

    klein = mittleres + 1e-10
    merkmale.rausch = float(
        np.exp(np.mean(np.log(klein))) / (float(np.mean(klein)) + 1e-10)
    )

    if mittleres.size >= 3:
        schwelle = float(mittleres.max()) * 0.05
        mitte = mittleres[1:-1]
        spitzen = (mitte > mittleres[:-2]) & (mitte >= mittleres[2:]) & (mitte > schwelle)
        merkmale.tonal = float(min(1.0, mitte[spitzen].sum() / gesamt))


def _huelle(mono: np.ndarray, rate: int, frame: int = 512, hop: int = 256) -> Tuple[np.ndarray, float]:
    """Berechnet die Lautstaerkshuelle (Effektivwert pro Zeitfenster)."""
    if mono.size < frame:
        mono = np.pad(mono, (0, frame - mono.size))
    anzahl = 1 + (mono.size - frame) // hop
    if anzahl <= 0:
        return np.zeros(1, dtype=np.float32), hop / float(rate)

    summe = np.zeros(anzahl, dtype=np.float64)
    for blockstart in range(0, anzahl, 1024):
        blockende = min(anzahl, blockstart + 1024)
        indizes = np.arange(frame)[None, :] + hop * np.arange(blockstart, blockende)[:, None]
        block = mono[indizes].astype(np.float64)
        summe[blockstart:blockende] = (block ** 2).mean(axis=1)
    return np.sqrt(summe).astype(np.float32), hop / float(rate)


def _huelle_merkmale(huelle: np.ndarray, sek_pro_rahmen: float) -> Tuple[float, float, int]:
    """Ermittelt Anschlagszeit, Ausklingzeit und Anzahl der Transienten."""
    if huelle.size == 0:
        return 0.0, 0.0, 0
    spitze = int(np.argmax(huelle))
    hoechster = float(huelle[spitze])
    if hoechster <= 1e-6:
        return 0.0, 0.0, 0

    start = spitze
    while start > 0 and huelle[start - 1] > 0.10 * hoechster:
        start -= 1
    anschlag = max(0.0, (spitze - start) * sek_pro_rahmen)

    ende = spitze
    while ende < huelle.size - 1 and huelle[ende] > 0.05 * hoechster:
        ende += 1
    auskling = max(0.0, (ende - spitze) * sek_pro_rahmen)

    schwelle = 0.35 * hoechster
    anschlaege = 0
    aktiv = False
    for wert in huelle:
        if wert >= schwelle:
            if not aktiv:
                anschlaege += 1
                aktiv = True
        elif wert < 0.5 * schwelle:
            aktiv = False

    return anschlag, auskling, anschlaege


def _rhythmus(huelle: np.ndarray, sek_pro_rahmen: float) -> Tuple[float, float]:
    """Schaetzt rhythmische Wiederholung und Tempo ueber eine Autokorrelation."""
    if huelle.size < 16 or sek_pro_rahmen <= 0:
        return 0.0, 0.0

    fluss = np.diff(huelle.astype(np.float64))
    fluss = np.maximum(fluss, 0.0)
    if float(fluss.max()) <= 1e-9:
        return 0.0, 0.0

    fluss = fluss - fluss.mean()
    laenge = fluss.size
    groesse = 1
    while groesse < 2 * laenge:
        groesse *= 2

    spektrum = np.fft.rfft(fluss, groesse)
    autokorrelation = np.fft.irfft(spektrum * np.conj(spektrum), groesse)[:laenge]
    if autokorrelation[0] <= 1e-12:
        return 0.0, 0.0
    autokorrelation = autokorrelation / autokorrelation[0]

    lag_min = max(1, int(round((60.0 / 220.0) / sek_pro_rahmen)))
    lag_max = min(laenge - 1, int(round((60.0 / 45.0) / sek_pro_rahmen)))
    if lag_max <= lag_min:
        return 0.0, 0.0

    bereich = autokorrelation[lag_min:lag_max + 1]
    lag = lag_min + int(np.argmax(bereich))
    staerke = float(_begrenze(autokorrelation[lag]))
    bpm = 60.0 / (lag * sek_pro_rahmen) if lag > 0 else 0.0
    return staerke, bpm


def analysiere(pfad: Path) -> Merkmale:
    """Analysiert eine Audiodatei akustisch und liefert alle Messwerte."""
    mono, rate, kanaele = audio_laden(pfad)
    if rate <= 0:
        raise ValueError("Ungueltige Abtastrate")

    dauer = float(mono.size) / float(rate)
    merkmale = Merkmale(dauer=dauer, abtastrate=int(rate), kanaele=int(kanaele))
    if mono.size == 0:
        return merkmale

    if mono.size > int(rate * MAX_ANALYSE_SEKUNDEN):
        laenge = int(rate * MAX_ANALYSE_SEKUNDEN)
        start = max(0, mono.size // 2 - laenge // 2)
        mono = mono[start:start + laenge]
        if mono.size == 0:
            return merkmale

    mono = mono - float(np.mean(mono))
    maxima = float(np.max(np.abs(mono)))
    effektiv = float(np.sqrt(np.mean(mono ** 2)))
    merkmale.pegel = 20.0 * math.log10(effektiv) if effektiv > 1e-9 else -120.0
    merkmale.crest = maxima / effektiv if effektiv > 1e-9 else 0.0
    if maxima <= 1e-9:
        return merkmale
    mono = mono / maxima

    _spektrale_merkmale(mono, rate, merkmale)

    huelle, sek_pro_rahmen = _huelle(mono, rate)
    anschlag, auskling, anschlaege = _huelle_merkmale(huelle, sek_pro_rahmen)
    merkmale.anschlag = anschlag
    merkmale.auskling = auskling
    merkmale.anschlaege = anschlaege
    merkmale.anschlaege_sek = anschlaege / dauer if dauer > 0 else 0.0
    merkmale.periodik, merkmale.bpm = _rhythmus(huelle, sek_pro_rahmen)
    return merkmale


# ---------------------------------------------------------------------------
# Klassifikation
# ---------------------------------------------------------------------------


# Marken- und Packnamen beschreiben keinen Klang. "NOISE MASTERS" darf
# z. B. einen Synth-Loop nicht zu FX machen.
_MARKEN_PHRASEN = (
    r"\bnoise[\s_]+masters\b",
    r"\bkulture\b",
    r"\bcharge\b",
    r"\bsiik[\s_]+sounds\b",
    r"\bthick[\s_]+sounds\b",
    r"\bloopcloud\b",
    r"\bloopmasters\b",
    r"\bsonic[\s_]+academy\b",
    r"\bonezero\b",
    r"\bone[\s_]+zero\b",
)


def _text_woerter(text: str) -> Set[str]:
    """Zerlegt einen Text in normalisierte Suchwoerter."""
    # Vor dem Umlaut-Ersetzen kleinschreiben: sonst wuerde aus "BÄSSE"
    # "basse" statt "baesse", weil _text_normalisieren erst ersetzt und
    # danach erst klein schreibt.
    text = text.lower()
    for marke in _MARKEN_PHRASEN:
        text = re.sub(marke, " ", text, flags=re.IGNORECASE)
    return {wort for wort in _text_normalisieren(text).split() if wort}


def _woerter(pfad: Path) -> Set[str]:
    """Sammelt Suchwoerter aus Dateiname und den beiden letzten Ordnernamen."""
    teile = [pfad.stem]
    eltern = list(pfad.parent.parts)
    teile.extend(eltern[-2:])
    return _text_woerter(" ".join(teile))


def _schluessel_punkte(woerter: Set[str], tabelle: Dict[str, Sequence[str]]) -> Dict[str, float]:
    """Vergibt Punkte fuer passende Schluesselwoerter im Namen."""
    punkte: Dict[str, float] = {}
    for kategorie, liste in tabelle.items():
        treffer = len({wort for wort in liste if wort in woerter})
        if treffer:
            punkte[kategorie] = 4.0 + 0.6 * (treffer - 1)
    return punkte


# Eigenstaendige Percussion-Gruppen samt Pruef-Reihenfolge. Rides,
# Cymbals, Toms und Congas bleiben vor dem allgemeinen Percussions-Filter
# geschuetzt.
PERKUSSION_REIHENFOLGE: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("Rides", ("ride", "rides", "bellride", "pingride", "ridebell")),
    ("Cymbals", (
        "crash", "crashes", "splash", "china", "revcymbal",
    )),
    ("Toms", (
        "tom", "toms", "floortom", "racktom", "lowtom", "midtom", "hitom",
        "tomtom",
    )),
    ("Congas", ("conga", "congas", "quinto", "tumba")),
)

# Allgemeine Percussion-Instrumente. Sie kommen zuletzt, damit Ride,
# Cymbal, Tom, Conga und die Hats nie in Percussions landen.
PERKUSSION_ALLGEMEIN: Tuple[str, ...] = (
    "perc", "percs", "percussion", "percussions", "shaker", "shakers",
    "tambourine", "tamb", "bongo", "bongos", "cowbell", "cowbells", "clave",
    "claves", "woodblock", "woodblocks", "triangle", "triangles", "rimshot",
    "rimshots", "block", "blocks", "bell", "bells", "chime", "chimes", "gong",
    "gongs",
)



def _enthaelt_begriff(
    woerter: Set[str], stiele: Set[str], kompakt: str, begriffe: Sequence[str]
) -> bool:
    """Prueft Begriffe als Wort, Plural-Stamm oder zusammengeschriebene Form."""
    for begriff in begriffe:
        if begriff in woerter or begriff in stiele:
            return True
        # Zusammengeschriebene Formen wie "bellride" oder "floortom".
        if len(begriff) > 4 and begriff in kompakt:
            # Nicht treffen, wenn der Begriff nur mitten in einem einzelnen
            # Wort steckt ("break" in "breakthesilence").
            if not any(begriff in wort for wort in woerter):
                return True
    return False


def _hats_kategorie(
    woerter: Set[str], stiele: Set[str], kompakt: str
) -> Optional[str]:
    """Erkennt Open Hats, Closed Hats und Hats aus dem Dateinamen."""
    hats = _enthaelt_begriff(
        woerter, stiele, kompakt,
        (
            "hat", "hats", "hihat", "hihats", "highhat", "highhats", "hh",
            "openhat", "openhats", "openhihat", "openhihats", "openhighhat",
            "openhighhats", "closedhat", "closedhats", "closedhihat",
            "closedhihats", "closedhighhat", "closedhighhats",
        ),
    )
    if not hats:
        return None
    if _enthaelt_begriff(
        woerter, stiele, kompakt,
        (
            "open", "opened", "offen", "openhat", "openhats", "openhihat",
            "openhihats", "openhighhat", "openhighhats", "hatopen",
        ),
    ):
        return "Open Hats"
    if _enthaelt_begriff(
        woerter, stiele, kompakt,
        (
            "closed", "closedhat", "closedhats", "closedhihat",
            "closedhihats", "closedhighhat", "closedhighhats", "geschlossen",
            "hatclosed",
        ),
    ):
        return "Closed Hats"
    return "Hats"


def _drumfills(woerter: Set[str], stiele: Set[str], kompakt: str) -> bool:
    """Erkennt DrumFills auch als getrennte Woerter "drum fill"."""
    if _enthaelt_begriff(woerter, stiele, kompakt, ("drumfill", "drumfills")):
        return True
    trommel = bool({"drum", "drums"} & (woerter | stiele))
    fuellung = bool({"fill", "fills"} & (woerter | stiele))
    return trommel and fuellung


def _synthfills(woerter: Set[str], stiele: Set[str], kompakt: str) -> bool:
    """Erkennt Synth_Fills auch als getrennte Woerter "synth fill"."""
    if _enthaelt_begriff(
        woerter, stiele, kompakt,
        ("synthfill", "synthfills", "synth_fill", "synth_fills"),
    ):
        return True
    synth = bool({"synth", "synths", "synthesizer"} & (woerter | stiele))
    fuellung = bool({"fill", "fills"} & (woerter | stiele))
    return synth and fuellung


def _arps(woerter: Set[str], stiele: Set[str], kompakt: str) -> bool:
    """Erkennt Arp, Arps, Arpeggio und Arpeggios im Dateinamen."""
    return _enthaelt_begriff(
        woerter, stiele, kompakt,
        (
            "arp", "arps", "arpeggio", "arpeggios", "arpeggiated",
            "arpeggiator",
        ),
    )


def _granular_name(pfad: Path) -> bool:
    """Granular im Dateinamen gewinnt immer, unabhaengig von anderen Woertern."""
    woerter = _text_woerter(pfad.stem)
    if not woerter:
        return False
    stiele = {_plural_stamm(wort) for wort in woerter}
    kompakt = "".join(sorted(woerter))
    return _enthaelt_begriff(woerter, stiele, kompakt, ("granular", "granulars"))


def _buildups(woerter: Set[str], stiele: Set[str], kompakt: str) -> bool:
    """Erkennt Buildups auch als getrennte Woerter "build up" oder "build-ups"."""
    if _enthaelt_begriff(woerter, stiele, kompakt, ("buildup", "buildups")):
        return True
    hochziehen = bool({"build", "builds", "buildup", "buildups"} & (woerter | stiele))
    hoch = bool({"up", "ups"} & (woerter | stiele))
    return hochziehen and hoch


def _ist_buildup(pfad: Path) -> bool:
    """True, wenn der Dateiname selbst einen Buildup nennt."""
    woerter = _text_woerter(pfad.stem)
    if not woerter:
        return False
    stiele = {_plural_stamm(wort) for wort in woerter}
    kompakt = "".join(sorted(woerter))
    return _buildups(woerter, stiele, kompakt)


def _bassloops(woerter: Set[str], stiele: Set[str], kompakt: str) -> bool:
    """Erkennt Bass-Loops auch als getrennte Woerter "bass loop(s)"."""
    if _enthaelt_begriff(woerter, stiele, kompakt, ("bassloop", "bassloops")):
        return True
    bass = bool({"bass", "basses", "bassline", "basslines"} & (woerter | stiele))
    schleife = bool({"loop", "loops"} & (woerter | stiele))
    return bass and schleife


def _percussion_kategorie(woerter: Set[str]) -> Optional[str]:
    """Erkennt Percussion-Gruppen samt der festen Pruef-Reihenfolge.

    Erst Rides, Cymbals, Toms und Congas, dann Open Hats, Closed Hats und
    Hats, dann DrumFills und Riser; der allgemeine Percussions-Filter kommt
    zuletzt.
    """
    if not woerter:
        return None
    stiele = {_plural_stamm(wort) for wort in woerter}
    # Sortiert, damit z. B. Rim_Shot zuverlaessig als "rimshot" erkannt wird.
    kompakt = "".join(sorted(woerter))
    for kategorie, begriffe in PERKUSSION_REIHENFOLGE:
        if _enthaelt_begriff(woerter, stiele, kompakt, begriffe):
            return kategorie
    hats = _hats_kategorie(woerter, stiele, kompakt)
    if hats is not None:
        return hats
    if _drumfills(woerter, stiele, kompakt):
        return "DrumFills"
    if _enthaelt_begriff(woerter, stiele, kompakt, ("riser", "risers")):
        return "Riser"
    # Rev_Cymbal und Cymbal_Rev sind eigene Cymbals, auch im alten
    # Sammelordner.
    if "rev" in woerter and ({"cymbal", "cymbals"} & woerter):
        return "Cymbals"
    # Cymbal ohne Percussion ist eine eigene Cymbal-Kategorie; der alte
    # Sammelordner (Cymbal + Percussion) bleibt bewusst allgemein.
    if {"cymbal", "cymbals"} & woerter or "cymbal" in stiele:
        if {"perc", "percs", "percussion", "percussions"} & woerter:
            return "Percussions"
        return "Cymbals"
    if _enthaelt_begriff(woerter, stiele, kompakt, PERKUSSION_ALLGEMEIN):
        return "Percussions"
    return None


def _kit_name(pfad: Path) -> Optional[str]:
    """Erkennt "<NAME>_KIT" und liefert "NAME_KIT".

    Der Bezugsname steht vor "_KIT" und darf mehrere Woerter haben, z. B.
    I_FEEL_IT_KIT oder NEVER_BACK_DOWN_KIT. Pack-Codes, Marken und
    generische Bezeichnungen wie "Drum Kit" beenden den Namen, damit keine
    Sammelordner DRUM_KIT, UP_KIT oder IT_KIT entstehen. 808_KIT und
    909_KIT bleiben als Drum-Maschinen-Kits erhalten.
    """
    teile = [teil for teil in re.split(r"[_\-\s]+", pfad.stem) if teil]
    kit_index = None
    for nummer, teil in enumerate(teile):
        if teil.lower() == "kit":
            kit_index = nummer
            break
    if kit_index is None:
        return None

    namen = []
    for teil in reversed(teile[:kit_index]):
        klein = teil.lower()
        if klein in _KIT_STOPP:
            break
        if teil.isdigit():
            if teil in _KIT_DRUMMASCHINEN:
                namen.append(teil)
                continue
            # Tempo- oder Jahreszahlen wie 138 oder 174 sind kein Kitname.
            break
        if klein in _KIT_GENERISCH:
            # "DRUM_KIT" oder "BUILD_UP_KIT" beenden; in einem echten
            # Namen wie BREAK_THROUGH bleibt das Wort Teil des Namens.
            if not namen:
                break
            namen.append(teil)
            continue
        namen.append(teil)
        if len(namen) >= _KIT_MAX_TEILE:
            break

    if not namen:
        return None
    if all(teil.lower() in _KIT_GENERISCH for teil in namen):
        return None

    # Bei DL_KIT_ASTRO und FREE_KIT_CHEMIST steht der Kit-Name nach
    # "_KIT". Nur diese beiden Muster verwenden; GEORGE_KIT_SHORT
    # bleibt dagegen GEORGE_KIT.
    if namen and all(teil.upper() in ("DL", "FREE") for teil in namen):
        if kit_index + 1 < len(teile):
            nach = teile[kit_index + 1]
            nach_klein = nach.lower()
            if (
                nach_klein not in _KIT_GENERISCH
                and nach_klein not in _KIT_STOPP
                and not nach.isdigit()
            ):
                name = re.sub(r"[^A-Z0-9]+", "_", nach.upper()).strip("_")
                if name:
                    return "%s_KIT" % name
        return None

    name = "_".join(reversed(namen)).upper()
    name = name.replace("'", "").replace("\u2019", "")
    name = re.sub(r"[^A-Z0-9]+", "_", name).strip("_")[:60].strip("_")
    if not name:
        return None
    return "%s_KIT" % name


def _loop_namen_kategorie(pfad: Path) -> Optional[str]:
    """Eindeutige Instrumentnamen im Dateinamen bestimmen die Loop-Kategorie."""
    woerter = _text_woerter(pfad.stem)
    if not woerter:
        return None
    stiele = {_plural_stamm(wort) for wort in woerter}
    kompakt = "".join(sorted(woerter))
    if _granular_name(pfad):
        return "Granular"
    if _drumfills(woerter, stiele, kompakt):
        return "DrumFills"
    if _synthfills(woerter, stiele, kompakt):
        return "Synth_Fills"
    if _arps(woerter, stiele, kompakt):
        return "Arps"
    for kategorie, begriffe in LOOP_NAMENSKATEGORIEN:
        if _enthaelt_begriff(woerter, stiele, kompakt, begriffe):
            return kategorie
    # "Full Loop" ist ein kompletter Drum-Groove. Ein ausdrueckliches
    # Instrumentwort (Bass, Synth, Vocal, FX) hat oben schon gewonnen.
    if "full" in woerter:
        return "Drum-Loops"
    return None


def _vorrang_kategorie(woerter: Set[str], _akustik: str) -> Optional[str]:
    """Bevorzugt Namen vor Akustik: Granular, Vocals, Buildups, Bass-Loops.

    Granular gewinnt immer – auch vor Vocals. Vocals schlagen alle folgenden
    Kategorien; danach kommen Buildups und Bass-Loops vor den Drum-,
    Ride-, Cymbal-, Tom-, Conga- und Percussions-Filtern. Bass-Loops werden
    damit immer vor dem allgemeinen Bass erkannt.
    """
    if not woerter:
        return None
    stiele = {_plural_stamm(wort) for wort in woerter}
    kompakt = "".join(sorted(woerter))
    if _enthaelt_begriff(woerter, stiele, kompakt, ("granular", "granulars")):
        return "Granular"
    if _enthaelt_begriff(woerter, stiele, kompakt, ("vocal", "vocals", "vox")):
        return "Vocals"
    if _buildups(woerter, stiele, kompakt):
        return "Buildups"
    # Bass-Loops sind ein eigenes Ziel und duerfen nie im allgemeinen Bass landen.
    if _bassloops(woerter, stiele, kompakt):
        return "Bass-Loops"
    if _drumfills(woerter, stiele, kompakt):
        return "DrumFills"
    if _synthfills(woerter, stiele, kompakt):
        return "Synth_Fills"
    if _arps(woerter, stiele, kompakt):
        return "Arps"
    return _percussion_kategorie(woerter)


def _punkte_oneshots(m: Merkmale) -> Dict[str, float]:
    tief = m.sub + m.bass
    mittel_hoch = m.mittel + m.hoehen
    punkte: Dict[str, float] = {name: 0.0 for name in KATEGORIEN_ONESHOTS}

    punkte["Kicks"] = (
        2.6 * _begrenze((m.sub - 0.25) / 0.45)
        + 1.6 * _begrenze((tief - 0.50) / 0.35)
        + 1.6 * _begrenze((700.0 - m.zentroid) / 700.0)
        + 1.4 * _begrenze((0.020 - m.anschlag) / 0.020)
        + 0.8 * _begrenze((0.90 - m.dauer) / 0.90)
        + 0.6 * _begrenze((m.tonal - 0.25) / 0.40)
        - 2.5 * _begrenze((0.30 - m.sub) / 0.30)
    )

    punkte["Bass"] = (
        3.0 * _begrenze((tief - 0.40) / 0.35)
        + 2.0 * _begrenze((m.dauer - 0.45) / 0.80)
        + 1.2 * _begrenze((900.0 - m.zentroid) / 900.0)
        + 1.4 * _begrenze((m.tonal - 0.30) / 0.35)
        + 0.6 * _begrenze((m.anschlag - 0.010) / 0.100)
        - 1.6 * _begrenze((0.30 - m.dauer) / 0.30)
    )

    punkte["Snares"] = (
        2.4 * _begrenze((m.rausch - 0.20) / 0.35)
        + 1.8 * _begrenze((m.mittel - 0.28) / 0.35)
        + 1.0 * _begrenze((m.hoehen - 0.12) / 0.35)
        + 1.2 * _begrenze((0.012 - m.anschlag) / 0.012)
        + 0.8 * _begrenze((m.dauer - 0.10) / 0.40)
        + 0.8 * _begrenze((mittel_hoch - 0.45) / 0.40)
    )

    punkte["Claps"] = (
        2.4 * _begrenze((m.rausch - 0.28) / 0.35)
        + 1.6 * _begrenze((m.mittel - 0.25) / 0.35)
        + 1.2 * _begrenze((m.anschlaege - 1.5) / 3.0)
        + 0.8 * _begrenze((m.hoehen - 0.15) / 0.35)
        + 0.8 * _begrenze((0.40 - m.dauer) / 0.40)
    )

    punkte["Hats"] = (
        3.2 * _begrenze((m.hoehen - 0.35) / 0.35)
        + 2.0 * _begrenze((m.zentroid - 3500.0) / 4000.0)
        + 1.6 * _begrenze((0.45 - m.dauer) / 0.45)
        + 0.8 * _begrenze((m.rausch - 0.18) / 0.40)
        - 1.2 * _begrenze((m.sub - 0.20) / 0.20)
    )

    punkte["Cymbals"] = (
        1.8 * _begrenze((m.hoehen - 0.25) / 0.40)
        + 1.6 * _begrenze((m.zentroid - 2200.0) / 4000.0)
        + 2.0 * _begrenze((m.auskling - 0.15) / 0.60)
        + 1.0 * _begrenze((m.dauer - 0.50) / 1.00)
        + 0.8 * _begrenze((m.rausch - 0.20) / 0.40)
    )

    punkte["Synth_Keys"] = (
        2.6 * _begrenze((0.30 - m.rausch) / 0.30)
        + 2.2 * _begrenze((m.tonal - 0.30) / 0.40)
        + 1.4 * _begrenze((m.mittel - 0.20) / 0.40)
        + 1.2 * _begrenze((m.dauer - 0.20) / 1.20)
        + 0.8 * _begrenze((m.anschlag - 0.005) / 0.050)
    )

    punkte["Vocals"] = (
        1.8 * _begrenze((m.mittel - 0.35) / 0.35)
        + 1.4 * _begrenze((m.zentroid - 350.0) / 2500.0)
        + 1.0 * _begrenze((m.dauer - 0.40) / 1.00)
        + 1.0 * _begrenze((m.tonal - 0.20) / 0.40)
        + 0.8 * _begrenze((0.55 - m.rausch) / 0.40)
    )

    punkte["FX"] = (
        1.6 * _begrenze((m.rausch - 0.25) / 0.40)
        + 1.2 * _begrenze((m.dauer - 0.70) / 2.00)
        + 0.8 * _begrenze((m.auskling - 0.40) / 1.50)
    )

    return punkte


def _punkte_loops(m: Merkmale) -> Dict[str, float]:
    tief = m.sub + m.bass
    punkte: Dict[str, float] = {name: 0.0 for name in KATEGORIEN_LOOPS}

    punkte["Drum-Loops"] = (
        2.6 * _begrenze((m.periodik - 0.25) / 0.50)
        + 2.0 * _begrenze((m.rausch - 0.18) / 0.35)
        + 1.4 * _begrenze((m.anschlaege_sek - 2.0) / 6.0)
        + 1.0 * _begrenze((m.mittel + m.hoehen - 0.45) / 0.40)
        + 0.8 * _begrenze((0.35 - m.tonal) / 0.30)
        - 1.0 * _begrenze((2.0 - m.anschlaege_sek) / 2.0)
    )

    punkte["Bass-Loops"] = (
        3.0 * _begrenze((tief - 0.40) / 0.35)
        + 1.6 * _begrenze((900.0 - m.zentroid) / 900.0)
        + 1.4 * _begrenze((m.tonal - 0.28) / 0.40)
        + 0.8 * _begrenze((m.dauer - 1.20) / 3.00)
    )

    punkte["Melody_Synth-Loops"] = (
        2.6 * _begrenze((m.tonal - 0.30) / 0.40)
        + 2.0 * _begrenze((0.25 - m.rausch) / 0.25)
        + 1.2 * _begrenze((m.zentroid - 400.0) / 3000.0)
        + 0.8 * _begrenze((m.dauer - 1.00) / 4.00)
        - 1.0 * _begrenze((m.sub - 0.35) / 0.30)
    )

    punkte["Vocals"] = (
        1.4 * _begrenze((m.mittel - 0.35) / 0.35)
        + 0.9 * _begrenze((m.tonal - 0.20) / 0.40)
        + 0.7 * _begrenze((m.zentroid - 400.0) / 2500.0)
    )

    punkte["FX_Atmosphere"] = (
        1.8 * _begrenze((m.rausch - 0.22) / 0.40)
        + 1.6 * _begrenze((0.22 - m.periodik) / 0.22)
        + 1.0 * _begrenze((m.dauer - 2.00) / 6.00)
        + 0.8 * _begrenze((m.auskling - 0.80) / 2.00)
        + 1.8 * _begrenze((m.rausch - 0.60) / 0.35)
        + 1.2 * _begrenze((2.0 - m.anschlaege_sek) / 2.0)
    )

    return punkte


def _begriff_punkte(text: str, tabelle: Dict[str, Sequence[str]]) -> Dict[str, float]:
    """Bewertet Suchbegriffe in einem normalisierten Pfadtext."""
    woerter = set(text.split())
    stiele = {_plural_stamm(wort) for wort in woerter}
    kompakt = text.replace(" ", "")
    punkte: Dict[str, float] = {}
    for name, begriffe in tabelle.items():
        treffer: List[str] = []
        for begriff in begriffe:
            schluessel = begriff.replace(" ", "")
            if not schluessel:
                continue
            if len(begriff.split()) > 1:
                if schluessel in kompakt:
                    treffer.append(schluessel)
            elif len(begriff) <= 4:
                if begriff in woerter or begriff in stiele:
                    treffer.append(schluessel)
            elif begriff in woerter or begriff in stiele or begriff in kompakt:
                treffer.append(schluessel)
        if treffer:
            punkte[name] = (
                4.0
                + 0.3 * max(len(eintrag) for eintrag in treffer)
                + 0.8 * (len(treffer) - 1)
            )
    return punkte


def _genre_text(pfad: Path) -> str:
    """Dateiname und gesamter Quellpfad als normalisierter Genre-Suchtext."""
    return _text_normalisieren(" ".join([pfad.stem] + list(pfad.parent.parts)))


def _bester_name(
    text: str, tabelle: Dict[str, Sequence[str]], mindestpunkte: float
) -> str:
    """Liefert den besten Treffer einer Begriffstabelle ("" = keiner)."""
    punkte = _begriff_punkte(text, tabelle)
    if not punkte:
        return ""
    reihenfolge = list(tabelle)
    bester = max(punkte, key=lambda name: (punkte[name], -reihenfolge.index(name)))
    if punkte[bester] < mindestpunkte:
        return ""
    return bester


def erkenne_genre_teile(pfad: Path) -> Tuple[str, str]:
    """Erkennt (Hauptgenre, Subgenre) aus Quellordnern und Dateinamen."""
    text = _genre_text(pfad)
    haupt = _bester_name(text, GENRE_BEGRIFFE, HAUPTORDNER_MINDESTPUNKTE)
    if haupt:
        familie = GENRE_FAMILIE.get(haupt, haupt)
        subgenre = GENRE_SUBGENRE.get(haupt, "")
        if not subgenre:
            subgenre = _bester_name(
                text,
                SUBGENRE_BEGRIFFE.get(familie, {}),
                HAUPTORDNER_MINDESTPUNKTE,
            )
        return familie, subgenre
    for familie, tabelle in SUBGENRE_BEGRIFFE.items():
        subgenre = _bester_name(text, tabelle, HAUPTORDNER_MINDESTPUNKTE)
        if subgenre:
            return familie, subgenre
    return "", ""


def erkenne_genre(pfad: Path) -> str:
    """Erkennt das Hauptgenre aus Quellordnern und Dateinamen."""
    return erkenne_genre_teile(pfad)[0]


def _eigene_namen(eigene: Sequence[str]) -> List[str]:
    return [name.strip() for name in eigene if name.strip()]


def _akustik_begriffe(merkmale: Optional[Merkmale]) -> Set[str]:
    """Akustische Beschreibungen, die zu einem Sample passen."""
    if merkmale is None or merkmale.dauer <= 0.0 or merkmale.pegel <= -100.0:
        return set()
    begriffe: Set[str] = set()
    begriffe.add("hell" if merkmale.zentroid >= HELL_AB_HZ else "dunkel")
    if merkmale.dauer >= LOOP_AB_SEKUNDEN:
        begriffe.add("loop")
    else:
        begriffe.add("oneshot")
    if merkmale.tonal >= 0.25:
        begriffe.add("tonal")
    if merkmale.rausch >= 0.55:
        begriffe.add("percussive")
    return begriffe


def _eigene_punkte(
    pfad: Path, merkmale: Optional[Merkmale], eigene: Sequence[str]
) -> Dict[str, float]:
    """Bewertet eigene Hauptordner gegen Pfad, Dateiname und Audio-Merkmale."""
    text = _genre_text(pfad)
    akustik = _akustik_begriffe(merkmale)
    punkte: Dict[str, float] = {}
    for name in eigene:
        begriffe: List[str] = []
        for wort in _text_normalisieren(name).split():
            begriffe.append(wort)
            begriffe.extend(AKUSTIK_SYNONYME.get(wort, ()))
        if not begriffe:
            continue
        wert = _begriff_punkte(text, {name: tuple(begriffe)}).get(name, 0.0)
        treffer = sum(
            1 for wort in _text_normalisieren(name).split() if wort in akustik
        )
        if treffer:
            wert = max(wert, 2.0) + 0.8 * treffer
        if wert > 0.0:
            punkte[name] = wert
    return punkte


def hauptordner_waehlen(
    pfad: Path,
    modus: int,
    eigene: Sequence[str],
    plan: OrdnerPlan,
    wurzel: Optional[Path] = None,
    merkmale: Optional[Merkmale] = None,
) -> Tuple[str, str]:
    """Liefert (Hauptordner, Anzeige) fuer eine Datei; "" = kein Hauptordner."""
    if modus == HAUPTORDNER_AUTO:
        familie, subgenre = erkenne_genre_teile(pfad)
        if familie:
            anzeige = familie
            ordner = plan.waehle("", bereinige_ordner(familie))
            if subgenre:
                anzeige = "%s / %s" % (familie, subgenre)
                sauber = bereinige_ordner(subgenre)
                if sauber:
                    ordner = "%s/%s" % (ordner, plan.waehle(ordner, sauber))
            return ordner, anzeige
        for teil in reversed(_pfad_teile(pfad, wurzel)):
            if _bedeutender_kategorie_name(teil):
                name = bereinige_ordner(teil)
                return plan.waehle("", name), name
        return (
            plan.waehle("", HAUPTORDNER_FALLBACK),
            HAUPTORDNER_ANZEIGE_ALLGEMEIN,
        )
    if modus == HAUPTORDNER_EIGENE:
        namen = _eigene_namen(eigene)
        punkte = _eigene_punkte(pfad, merkmale, namen)
        if punkte:
            reihenfolge = list(namen)
            bester = max(
                punkte,
                key=lambda name: (punkte[name], len(name), -reihenfolge.index(name)),
            )
            if punkte[bester] >= 2.0:
                name = bereinige_ordner(bester) or PRESET_FALLBACK
                return plan.waehle("", name), name
        return (
            plan.waehle("", HAUPTORDNER_FALLBACK),
            HAUPTORDNER_ANZEIGE_ALLGEMEIN,
        )
    return "", ""


def ressourcen_pfad(*teile: str) -> Path:
    """Pfad zu mitgelieferten Dateien - auch im PyInstaller-Build (_MEIPASS)."""
    basis = getattr(sys, "_MEIPASS", None)
    if basis:
        return Path(basis).joinpath(*teile)
    return Path(__file__).resolve().parent.joinpath(*teile)


def benutzer_daten_ordner() -> Path:
    """Beschreibbarer Benutzerordner fuer dauerhafte Einstellungen."""
    if sys.platform == "win32":
        basis = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if not basis:
            basis = str(Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        basis = str(Path.home() / "Library" / "Application Support")
    else:
        basis = os.environ.get("XDG_DATA_HOME") or str(
            Path.home() / ".local" / "share"
        )
    ordner = Path(basis) / "SampleOrganizer"
    try:
        ordner.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return ordner


def konfigurations_pfad() -> Path:
    """Dauerhafte config.json im beschreibbaren Benutzerordner."""
    ziel = benutzer_daten_ordner() / HAUPTORDNER_DATEI
    if not ziel.exists():
        # Beim ersten Start die vorhandene Einstellung einmalig uebernehmen.
        alt = Path(__file__).resolve().parent / HAUPTORDNER_DATEI
        try:
            if alt.is_file():
                shutil.copy2(str(alt), str(ziel))
        except OSError:
            pass
    return ziel


def _konfig_daten() -> Dict[str, str]:
    """Liest alle gespeicherten Einstellungen aus config.json."""
    pfad = konfigurations_pfad()
    try:
        with open(pfad, "r", encoding="utf-8") as datei:
            daten = json.load(datei)
    except Exception:
        return {}
    if not isinstance(daten, dict):
        return {}
    return {
        schluessel: wert
        for schluessel, wert in daten.items()
        if isinstance(schluessel, str) and isinstance(wert, str)
    }


def _konfig_schreiben(daten: Dict[str, str]) -> None:
    """Schreibt alle Einstellungen nach config.json."""
    # Fruaehere Klangfarben-Option restlos aus config.json entfernen.
    daten.pop("klangfarbe", None)
    daten.pop("klangfarbe_anhaengen", None)
    pfad = konfigurations_pfad()
    try:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        with open(pfad, "w", encoding="utf-8") as datei:
            json.dump(daten, datei, ensure_ascii=False, indent=2)
    except OSError:
        pass


def konfig_laden() -> str:
    """Liest die zuletzt gespeicherten eigenen Hauptordner (config.json)."""
    wert = _konfig_daten().get(HAUPTORDNER_SCHLUESSEL)
    if isinstance(wert, str):
        return wert
    return HAUPTORDNER_BEISPIEL


def haupt_modus_laden() -> int:
    """Liest den gespeicherten Hauptordner-Modus aus config.json."""
    wert = _konfig_daten().get(HAUPTORDNER_MODUS_SCHLUESSEL)
    if isinstance(wert, str) and wert.strip().isdigit():
        index = int(wert)
        if 0 <= index < len(HAUPTORDNER_MODI):
            return index
    # Noch kein gespeicherter Wert: Genres automatisch erkennen.
    return HAUPTORDNER_AUTO


def haupt_modus_speichern(index: int) -> None:
    """Speichert den gewaehlten Hauptordner-Modus in config.json."""
    daten = _konfig_daten()
    daten[HAUPTORDNER_MODUS_SCHLUESSEL] = str(int(index))
    _konfig_schreiben(daten)


def konfig_speichern(eigene: str) -> None:
    """Speichert die eigenen Hauptordner in config.json."""
    daten = _konfig_daten()
    daten[HAUPTORDNER_SCHLUESSEL] = eigene
    _konfig_schreiben(daten)


def _endung_bereinigen(teil: str) -> str:
    """Macht aus "ksd" oder ".KSD" die Endung ".ksd" (sonst leer)."""
    text = teil.strip().lower().lstrip(".")
    if not re.fullmatch(r"[a-z0-9]{1,12}", text):
        return ""
    return "." + text


def zusatz_endungen_setzen(text: str) -> None:
    """Uebernimmt die selbst eingetragenen Preset-Endungen (kommagetrennt)."""
    PRESET_ENDUNGEN_ZUSATZ.clear()
    for teil in text.split(","):
        endung = _endung_bereinigen(teil)
        if endung:
            PRESET_ENDUNGEN_ZUSATZ.add(endung)


def zusatz_endungen_laden() -> str:
    """Liest die zusaetzlichen Preset-Endungen aus config.json."""
    wert = _konfig_daten().get(PRESET_ENDUNGEN_ZUSATZ_SCHLUESSEL)
    if isinstance(wert, str):
        return wert
    return ""


def zusatz_endungen_speichern(text: str) -> None:
    """Speichert die zusaetzlichen Preset-Endungen in config.json."""
    daten = _konfig_daten()
    daten[PRESET_ENDUNGEN_ZUSATZ_SCHLUESSEL] = text
    _konfig_schreiben(daten)


def _sekunden_lesen(text: object) -> float:
    """Liest eine Sekundenzahl; ungueltig, leer oder negativ -> 1,8."""
    if not isinstance(text, str):
        return LOOP_AB_STANDARD
    try:
        wert = float(text.strip().replace(",", "."))
    except ValueError:
        return LOOP_AB_STANDARD
    if not math.isfinite(wert) or wert < 0.0:
        return LOOP_AB_STANDARD
    return wert


def loop_grenze_anzeige(wert: float) -> str:
    """Formatiert die Grenze ohne unnoetige Nullen, z. B. 1.8 oder 2.25."""
    if wert == 0.0:
        return "0"
    text = repr(float(wert))
    if text.endswith(".0"):
        text = text[:-2]
    return text or "0"


def loop_grenze_laden() -> float:
    """Liest die One-Shot/Loop-Grenze aus config.json."""
    wert = _konfig_daten().get(LOOP_AB_SCHLUESSEL)
    if not isinstance(wert, str):
        return LOOP_AB_STANDARD
    return _sekunden_lesen(wert)


def loop_grenze_speichern() -> None:
    """Speichert die aktuelle One-Shot/Loop-Grenze in config.json."""
    daten = _konfig_daten()
    daten[LOOP_AB_SCHLUESSEL] = loop_grenze_anzeige(LOOP_AB_SEKUNDEN)
    _konfig_schreiben(daten)


# ---------------------------------------------------------------------------
# Sprachen: alle Texte liegen in languages.json, die Auswahl in config.json
# ---------------------------------------------------------------------------

SPRACHEN_DATEI = "languages.json"
SPRACHEN_SCHLUESSEL = "sprache"
SPRACHEN_STANDARD = "English"

TEXTE: Dict[str, Dict[str, str]] = {}
SPRACHEN: List[str] = []
SPRACHE = SPRACHEN_STANDARD


def sprachen_laden() -> None:
    """Laedt alle UI-Texte aus languages.json (UTF-8)."""
    global TEXTE, SPRACHEN
    pfad = ressourcen_pfad(SPRACHEN_DATEI)
    try:
        with open(pfad, "r", encoding="utf-8") as datei:
            daten = json.load(datei)
    except Exception:
        TEXTE, SPRACHEN = {}, []
        return
    if not isinstance(daten, dict):
        TEXTE, SPRACHEN = {}, []
        return
    geladen: Dict[str, Dict[str, str]] = {}
    for name, eintrag in daten.items():
        if not isinstance(name, str) or not isinstance(eintrag, dict):
            continue
        geladen[name] = {
            schluessel: wert
            for schluessel, wert in eintrag.items()
            if isinstance(schluessel, str) and isinstance(wert, str)
        }
    TEXTE = geladen
    SPRACHEN = list(geladen)


def sprache_waehlen() -> str:
    """Gespeicherte Sprache oder English beim allerersten Start."""
    wert = _konfig_daten().get(SPRACHEN_SCHLUESSEL, "")
    if wert in TEXTE:
        return wert
    return SPRACHEN_STANDARD


def sprache_speichern(name: str) -> None:
    """Speichert die gewaehlte Sprache dauerhaft in config.json."""
    daten = _konfig_daten()
    daten[SPRACHEN_SCHLUESSEL] = name
    _konfig_schreiben(daten)


def t(schluessel: str, **werte: object) -> str:
    """Liefert den Text eines Schluessels in der aktuellen Sprache."""
    text = TEXTE.get(SPRACHE, {}).get(schluessel)
    if text is None:
        # Neue Schluessel zuerst auf Englisch anzeigen statt auf Deutsch.
        text = TEXTE.get("English", {}).get(schluessel)
    if text is None:
        text = TEXTE.get(SPRACHEN_STANDARD, {}).get(schluessel, schluessel)
    if werte:
        try:
            return text.format(**werte)
        except (KeyError, IndexError, ValueError):
            return text
    return text

VERBOTENE_DATEIZEICHEN = '<>:"/\\|?*'


def dateinamen_bereinigen(name: str) -> str:
    """Entfernt fuer Windows unzulaessige Zeichen aus einem Dateinamen."""
    return "".join(
        "_" if zeichen in VERBOTENE_DATEIZEICHEN or ord(zeichen) < 32 else zeichen
        for zeichen in name
    ).strip().rstrip(".")


def dateien_identisch(quelle: Path, vorhanden: Path) -> bool:
    """True nur bei gleichem Inhalt, nicht bloss gleichem Namen und Groesse."""
    try:
        if not vorhanden.is_file():
            return False
        if vorhanden.stat().st_size != quelle.stat().st_size:
            return False

        def fingerprint(pfad: Path) -> bytes:
            summe = hashlib.sha256()
            with pfad.open("rb") as datei:
                for block in iter(lambda: datei.read(1024 * 1024), b""):
                    summe.update(block)
            return summe.digest()

        return fingerprint(quelle) == fingerprint(vorhanden)
    except OSError:
        return False


def haupt_modi() -> List[str]:
    """Uebersetzte Auswahl der Hauptordner-Aufteilung."""
    return [t("haupt_0"), t("haupt_1"), t("haupt_2")]


def note_modi() -> List[str]:
    """Uebersetzte Auswahl der Noten-Sortierung."""
    return [t("note_0"), t("note_1")]


sprachen_laden()
SPRACHE = sprache_waehlen()
LOOP_AB_SEKUNDEN = loop_grenze_laden()


def _ordner_art(pfad: Path) -> Optional[str]:
    """Loop/One-Shot aus dem Quellordner, nicht aus Pack- oder Markennamen."""
    for teil in reversed(pfad.parent.parts[-4:]):
        woerter = _text_woerter(teil)
        if not woerter:
            continue
        if (
            {"oneshot", "oneshots", "shots", "shot"} & woerter
            or ("one" in woerter and "shot" in woerter)
        ):
            return "one-shot"
        if {"loop", "loops"} & woerter:
            return "loop"
        # Drum Fills sind kurze Loop-Fills; nicht als One-Shot einsortieren.
        if {"fill", "fills"} & woerter:
            return "loop"
    return None


def _vocal_hinweis(pfad: Path, woerter: Set[str]) -> bool:
    """Vocals auch aus dem Quellordner und aus Kuerzeln wie DFVOX1."""
    if any("vox" in wort or "vocal" in wort for wort in woerter):
        return True
    for teil in reversed(pfad.parent.parts[-3:]):
        if _text_woerter(teil) & {"vocal", "vocals", "vox", "hook", "hooks"}:
            return True
    return False


def _fx_hinweis(pfad: Path, woerter: Set[str]) -> bool:
    """FX/Impacts auch aus dem Quellordner erkennen."""
    if {"fx", "sfx"} & woerter:
        return True
    for teil in reversed(pfad.parent.parts[-3:]):
        if _text_woerter(teil) & {
            "fx", "sfx", "impact", "impacts", "transition",
            "transitions", "sweep", "sweeps",
        }:
            return True
    return False


def klassifiziere(pfad: Path, merkmale: Merkmale) -> Tuple[str, str]:
    """Liefert (Kategorie, Zielordner) fuer eine Datei."""
    # Drum-Kits werden nur ueber den Kit-Namen gruppiert, unabhaengig
    # davon, ob es Kicks, Snares, Full-Loops oder One-Shots sind.
    kit = _kit_name(pfad)
    if kit:
        return "Drum-Kits", "%s/%s" % (ORDNER_DRUMKITS, kit)
    # Ein Buildup ist weder Loop noch One-Shot: Er bekommt einen
    # eigenen Ordner und wird nicht akustisch umsortiert.
    if _ist_buildup(pfad):
        return "Buildups", ORDNER_BUILDUPS
    if _granular_name(pfad):
        # Granular im Dateinamen gewinnt immer; One-Shot/Loop bleibt getrennt.
        ordner_art = _ordner_art(pfad)
        namenswoerter = _text_woerter(pfad.stem)
        if ordner_art == "one-shot":
            ist_loop = False
        elif ordner_art == "loop":
            ist_loop = True
        else:
            ist_loop = (
                "loop" in namenswoerter
                or "bpm" in namenswoerter
                or merkmale.dauer >= LOOP_AB_SEKUNDEN
            )
        basis = ORDNER_LOOPS if ist_loop else ORDNER_ONESHOTS
        return "Granular", "%s/Granular" % basis
    woerter = _woerter(pfad)
    ordner_art = _ordner_art(pfad)
    if ordner_art == "one-shot":
        ist_loop = False
    elif ordner_art == "loop":
        ist_loop = True
    else:
        ist_loop = (
            "loop" in woerter
            or "bpm" in woerter
            or merkmale.dauer >= LOOP_AB_SEKUNDEN
        )

    if ist_loop:
        punkte = _punkte_loops(merkmale)
        schluessel = _schluessel_punkte(woerter, SCHLUESSELWORTE_LOOPS)
        kategorien = KATEGORIEN_LOOPS
        ordner_basis = ORDNER_LOOPS
        fallback = FALLBACK_LOOP
        mindestpunkte = 2.0
    else:
        punkte = _punkte_oneshots(merkmale)
        schluessel = _schluessel_punkte(woerter, SCHLUESSELWORTE_ONESHOTS)
        kategorien = KATEGORIEN_ONESHOTS
        ordner_basis = ORDNER_ONESHOTS
        fallback = FALLBACK_ONESHOT
        mindestpunkte = 2.4

    for kategorie, wert in schluessel.items():
        if kategorie in punkte:
            punkte[kategorie] += wert

    # Leere oder stumme Dateien bekommen die neutrale Fallback-Kategorie.
    if merkmale.dauer <= 0.0 or merkmale.pegel <= -100.0:
        bester = fallback
    else:
        # Namen sind bei Percussion und Vocals eindeutiger als die Akustik.
        # Die feste Reihenfolge verhindert, dass Rides oder Toms in
        # Percussions landen; Granular gewinnt immer.
        bester = max(kategorien, key=lambda name: punkte.get(name, 0.0))
        if punkte.get(bester, 0.0) < mindestpunkte:
            bester = fallback
        # Bei Loops entscheidet zuerst ein eindeutiger Instrumentname im
        # Dateinamen; sonst bleiben die akustischen Punkte entscheidend.
        if _vocal_hinweis(pfad, woerter):
            bester = "Vocals"
        elif _fx_hinweis(pfad, woerter) and not (
            not ist_loop and "riser" in woerter
        ):
            bester = "FX_Atmosphere" if ist_loop else "FX"
        else:
            vorrang = (
                _loop_namen_kategorie(pfad)
                if ist_loop
                else _vorrang_kategorie(woerter, bester)
            )
            if vorrang is not None:
                bester = vorrang

    return bester, "%s/%s" % (ordner_basis, bester)


# ---------------------------------------------------------------------------
# Noten / Grundton: Dateiname und Audio-Analyse
# ---------------------------------------------------------------------------


def _note_aus_token(token: str) -> Optional[str]:
    """Wandelt einen Namensteil wie C, F#3, Am, Gmin oder Db in eine Note um."""
    treffer = _NOTE_TOKEN.match(token)
    if treffer is None:
        return None
    buchstabe, vorzeichen, _oktave, _geschlecht = treffer.groups()
    # Ein einzelnes kleingeschriebenes "a"/"c" ist meist kein Notenname.
    if len(token) == 1 and token.islower():
        return None
    index = _NOTE_INDEX.get(buchstabe.lower())
    if index is None:
        return None
    if vorzeichen == "#":
        index += 1
    elif vorzeichen == "b":
        index -= 1
    return NOTEN[index % 12]


def _note_aus_dateiname(pfad: Path) -> Optional[str]:
    """Sucht Noten- und Tonart-Angaben im Dateinamen."""
    for token in re.split(r"[^A-Za-z0-9#]+", pfad.stem):
        if not token:
            continue
        note = _note_aus_token(token)
        if note is not None:
            return note
    return None


def _note_aus_chroma(staerken: np.ndarray) -> Optional[str]:
    """Liefert die deutlichste Note aus den 12 Chroma-Werten (oder None)."""
    gesamt = float(np.sum(staerken))
    if not np.isfinite(gesamt) or gesamt <= 1e-12:
        return None
    anteile = staerken / gesamt
    reihenfolge = np.argsort(anteile)[::-1]
    bester = int(reihenfolge[0])
    zweiter = float(anteile[reihenfolge[1]])
    # Ohne klaren Vorsprung bleibt der Grundton unklar.
    if anteile[bester] < 0.16 or anteile[bester] < 1.12 * zweiter:
        return None
    return NOTEN[bester]


def _note_aus_audio(pfad: Path) -> Optional[str]:
    """Ermittelt den dominanten Grundton akustisch (Chroma-Analyse)."""
    try:
        import librosa  # type: ignore
    except Exception:
        librosa = None

    if librosa is not None:
        try:
            daten, rate = librosa.load(
                str(pfad), sr=22050, mono=True, duration=MAX_ANALYSE_SEKUNDEN
            )
            if daten is not None and daten.size >= 4096:
                chroma = librosa.feature.chroma_cqt(y=daten, sr=rate)
                return _note_aus_chroma(np.asarray(chroma.sum(axis=1), dtype=np.float64))
        except Exception:
            pass

    # Ohne librosa: eigene Chroma-Analyse ueber die FFT (chroma_cqt-aehnlich).
    try:
        mono, rate, _kanaele = audio_laden(pfad)
    except Exception:
        return None
    if rate <= 0 or mono.size < 2048:
        return None
    if mono.size > int(rate * MAX_ANALYSE_SEKUNDEN):
        laenge = int(rate * MAX_ANALYSE_SEKUNDEN)
        start = max(0, mono.size // 2 - laenge // 2)
        mono = mono[start:start + laenge]
    if mono.size < 2048:
        return None

    mono = mono - float(np.mean(mono))
    maximum = float(np.max(np.abs(mono)))
    if maximum <= 1e-9:
        return None
    mono = mono / maximum

    n_fft = 4096
    hop = 2048
    if mono.size < n_fft:
        mono = np.pad(mono, (0, n_fft - mono.size))
    anzahl = 1 + (mono.size - n_fft) // hop
    if anzahl <= 0:
        return None

    freqs = np.fft.rfftfreq(n_fft, 1.0 / float(rate))
    maske = (freqs >= 55.0) & (freqs <= 2000.0)
    if not bool(np.any(maske)):
        return None
    band_freqs = freqs[maske]
    with np.errstate(divide="ignore"):
        noten_index = np.mod(
            np.round(12.0 * np.log2(band_freqs / 440.0)).astype(int) + 9, 12
        )

    fenster = np.hanning(n_fft).astype(np.float32)
    staerken = np.zeros(12, dtype=np.float64)
    for blockstart in range(0, anzahl, 64):
        blockende = min(anzahl, blockstart + 64)
        indizes = (
            np.arange(n_fft)[None, :]
            + hop * np.arange(blockstart, blockende)[:, None]
        )
        spektrum = np.abs(np.fft.rfft(mono[indizes] * fenster, axis=1))
        leistung = spektrum[:, maske].astype(np.float64) ** 2
        staerken += np.bincount(
            noten_index, weights=leistung.sum(axis=0), minlength=12
        )

    return _note_aus_chroma(staerken)


def _note_aus_nummer(nummer: int) -> str:
    """MIDI-Notennummer (60 = C4) als Name der 12 Kreuz-Noten."""
    return NOTEN[int(nummer) % 12]


def _note_aus_midi(pfad: Path) -> Optional[str]:
    """Liest die echten MIDI-Noten-Events und liefert den Grundton."""
    try:
        import mido
    except Exception:
        return None
    try:
        datei = mido.MidiFile(str(pfad))
    except Exception:
        return None

    zaehler: Dict[int, int] = {}
    try:
        for spur in datei.tracks:
            for event in spur:
                if getattr(event, "type", "") != "note_on":
                    continue
                if int(getattr(event, "velocity", 0)) <= 0:
                    continue
                note = int(getattr(event, "note", 0))
                zaehler[note] = zaehler.get(note, 0) + 1
    except Exception:
        return None
    if not zaehler:
        return None

    # Tiefster haeufig gespielter Ton: bei Akkorden/Layern der Grundton.
    haeufigster = max(zaehler.values())
    kandidaten = [note for note, anzahl in zaehler.items() if anzahl >= 0.3 * haeufigster]
    return _note_aus_nummer(min(kandidaten))


def bestimme_note(
    pfad: Path, kategorie: str, alle_audio: bool, art: str = "sample"
) -> str:
    """Liefert den Noten-Ordner einer Datei ("" = kein Noten-Unterordner)."""
    note = _note_aus_dateiname(pfad)
    if note is not None:
        return note
    if art == "midi":
        # Bei Option A nur tonale MIDI-Kategorien, dynamische Ordner immer.
        if alle_audio or kategorie not in (MIDI_DRUM_KATEGORIE,):
            note = _note_aus_midi(pfad)
            if note is not None:
                return note
            return NOTE_OHNE_TONART
        return ""
    if alle_audio or kategorie in TONALE_KATEGORIEN:
        note = _note_aus_audio(pfad)
        if note is not None:
            return note
        return NOTE_OHNE_TONART
    return ""


# ---------------------------------------------------------------------------
# Synthesizer-Presets: Erkennung, Kategorien und Ordnernamen
# ---------------------------------------------------------------------------


def _text_normalisieren(text: str) -> str:
    """Kleinschreibung, Umlaute aufloesen, nur Worte aus a-z und 0-9 behalten."""
    text = (
        text.replace("\u00e4", "ae").replace("\u00f6", "oe").replace("\u00fc", "ue")
        .replace("\u00df", "ss").replace("\u00e9", "e").replace("\u00e8", "e")
        .replace("\u00e1", "a").replace("\u00e0", "a").replace("\u00f3", "o")
    )
    text = unicodedata.normalize("NFKD", text)
    text = "".join(zeichen for zeichen in text if not unicodedata.combining(zeichen))
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return " ".join(text.split())


def _plural_stamm(wort: str) -> str:
    """Entfernt eine einfache Plural-Endung ("Screeches" -> "screech")."""
    if len(wort) > 4 and wort.endswith("es") and wort[-3] in "cgshxz":
        return wort[:-2]
    if len(wort) > 3 and wort.endswith("s") and not wort.endswith("ss"):
        return wort[:-1]
    return wort


def _ordner_schluessel(name: str) -> str:
    """Vergleichsschluessel ohne Schreibweise, Trennzeichen, Plural-Endungen
    und Fuellwoerter wie "FX" oder "Presets"."""
    woerter = _text_normalisieren(name).split()
    kurz = [_plural_stamm(wort) for wort in woerter if wort not in ORDNER_FUELLWOERTER]
    if not kurz:
        kurz = [_plural_stamm(wort) for wort in woerter]
    return "".join(kurz)


UNGUELTIGE_ZEICHEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def bereinige_ordner(name: str) -> str:
    """Macht aus einem Namen einen sauberen Windows-Ordnernamen."""
    text = UNGUELTIGE_ZEICHEN.sub(" ", name)
    teile = [teil for teil in re.split(r"[\s_\-]+", text) if teil]
    sauber: List[str] = []
    for teil in teile:
        if len(teil) > 1 and teil.isupper():
            sauber.append(teil)
        elif len(teil) == 1:
            sauber.append(teil.upper())
        else:
            sauber.append(teil[0].upper() + teil[1:])
    return "_".join(sauber)[:80].strip("._ ")


def _ist_version(wort: str) -> bool:
    return re.fullmatch(r"v?\d+([._]\d+)*[a-z]?", wort) is not None


def _ist_systemordner(name: str) -> bool:
    return _text_normalisieren(name) in PRESET_SYSTEMORDNER


def _ist_presetordner(name: str) -> bool:
    return bool(set(_text_normalisieren(name).split()) & PRESET_PRESETWOERTER)


def _bedeutender_kategorie_name(name: str) -> bool:
    """True, wenn ein Ordnername als Kategorie etwas aussagt."""
    text = _text_normalisieren(name)
    if not text:
        return False
    if all(_ist_version(wort) for wort in text.split()):
        return False
    return not (text in PRESET_ALLGEMEIN or _ist_presetordner(name))


def _bedeutender_synth_name(name: str) -> bool:
    text = _text_normalisieren(name)
    if not text or _ist_systemordner(name):
        return False
    if all(_ist_version(wort) for wort in text.split()):
        return False
    return not (text in PRESET_SYNTH_ALLGEMEIN or _ist_presetordner(name))


def _sieht_nach_synth(name: str) -> bool:
    """True bei Namen wie "Dune 3", "ANA 2" oder "Surge XT"."""
    if re.search(r"(?:^|[\s_\-])\d+(?:[\s_\-.]|$)|[A-Za-z]v\d", name, re.IGNORECASE):
        return True
    for teil in re.split(r"[\s_\-]+", name):
        if teil in ORDNER_ABKUERZUNGEN:
            continue
        if re.fullmatch(r"[A-Z]{2,4}", teil):
            return True
    return False


def _header_text(pfad: Path, max_bytes: int = 65536) -> str:
    """Liest lesbare Textstellen (z. B. Header-Tags) aus der Preset-Datei."""
    try:
        with open(pfad, "rb") as datei:
            rohdaten = datei.read(max_bytes)
    except OSError:
        return ""
    text = rohdaten.decode("latin-1", "ignore")
    teile = [teil for teil in re.split(r"[^A-Za-z0-9]+", text) if 2 <= len(teil) <= 40]
    return " ".join(teile[:400])


def _preset_pfad_text(pfad: Path) -> str:
    """Dateiname und Quellordner als normalisierter Suchtext."""
    return _text_normalisieren(" ".join([pfad.stem] + list(pfad.parent.parts)))


def _preset_text(pfad: Path) -> str:
    """Dateiname, Quellordner und lesbare Header-Tags als Suchtext."""
    return _text_normalisieren(_preset_pfad_text(pfad) + " " + _header_text(pfad))


def _punkte_preset(pfad: Path) -> Dict[str, float]:
    """Bewertet, wie gut ein Preset zu den festen Kategorien passt."""
    text = _preset_text(pfad)
    woerter = set(text.split())
    stiele = {_plural_stamm(wort) for wort in woerter}
    kompakt = text.replace(" ", "")
    punkte: Dict[str, float] = {}
    for kategorie, begriffe in PRESET_KATEGORIEN.items():
        treffer = 0
        for begriff in begriffe:
            if " " in begriff:
                if begriff.replace(" ", "") in kompakt:
                    treffer += 1
            elif len(begriff) <= 2:
                if begriff in woerter:
                    treffer += 1
            elif begriff in woerter or begriff in stiele or begriff in kompakt:
                treffer += 1
        if treffer:
            punkte[kategorie] = 3.0 + 0.8 * (treffer - 1)
    return punkte


def _pfad_teile(pfad: Path, wurzel: Optional[Path] = None) -> List[str]:
    """Elternordner unterhalb der Quelle (die Quelle selbst zaehlt nicht mit)."""
    if wurzel is not None:
        try:
            return list(pfad.parent.relative_to(wurzel).parts)
        except ValueError:
            pass
    return list(pfad.parent.parts)


def bestimme_preset_kategorie(pfad: Path, wurzel: Optional[Path] = None) -> str:
    """Feste Standard-Kategorie oder Name des urspruenglichen Ordners."""
    punkte = _punkte_preset(pfad)
    if punkte:
        bester = max(punkte, key=lambda name: punkte[name])
        if punkte[bester] >= PRESET_MINDESTPUNKTE:
            return bester
    for teil in reversed(_pfad_teile(pfad, wurzel)):
        if _bedeutender_kategorie_name(teil):
            return bereinige_ordner(teil)
    return PRESET_FALLBACK


def _synth_aus_pfad(pfad: Path, wurzel: Optional[Path] = None) -> str:
    """Synthesizer-Namen aus dem uebergeordneten Ordnerpfad ableiten."""
    teile = _pfad_teile(pfad, wurzel)
    if not teile:
        return ""
    naechster = len(teile) - 1
    for index in range(len(teile) - 1, -1, -1):
        if _ist_presetordner(teile[index]):
            naechster = index - 1
            break
    kandidaten = [
        teile[index]
        for index in range(naechster, -1, -1)
        if _bedeutender_synth_name(teile[index])
    ]
    for name in kandidaten:
        if _sieht_nach_synth(name):
            return bereinige_ordner(name)
    if kandidaten:
        return bereinige_ordner(kandidaten[0])
    return ""


def bestimme_synth(pfad: Path, wurzel: Optional[Path] = None) -> str:
    """Erkennt den Synthesizer an Endung und Ordnerpfad."""
    endung = pfad.suffix.lower()
    if endung == ".fxp":
        if "sylenth" in _preset_pfad_text(pfad).replace(" ", ""):
            return "Sylenth1"
        return "Serum_1"
    if endung in PRESET_SYNTHS:
        return PRESET_SYNTHS[endung]
    name = _synth_aus_pfad(pfad, wurzel)
    if name:
        return name
    rest = endung.lstrip(".")
    return "Presets_%s" % (rest.upper() if rest else "UNBEKANNT")


def ist_preset(pfad: Path) -> bool:
    """True, wenn die Datei ein Synthesizer-Preset ist (keine Systemdatei)."""
    endung = pfad.suffix.lower()
    if not endung:
        return False
    teile = pfad.parent.parts
    if any(_ist_systemordner(teil) for teil in teile):
        return False
    if endung in PRESET_ENDUNGEN or endung in PRESET_ENDUNGEN_ZUSATZ:
        return True
    if (
        endung in SAMPLE_ENDUNGEN
        or endung in BILD_ENDUNGEN
        or endung in TEXT_ENDUNGEN
        or endung in SYSTEM_ENDUNGEN
        or endung in MIDI_ENDUNGEN
    ):
        return False
    return any(_ist_presetordner(teil) for teil in teile)


class OrdnerPlan:
    """Fuehrt Ordner im Ziel zusammen und kennt bereits vorhandene Namen."""

    def __init__(self, ziel: Optional[Path]) -> None:
        self._ziel = ziel
        self._bekannt: Dict[str, Dict[str, str]] = {}

    def _vorhanden(self, eltern: str) -> Dict[str, str]:
        namen = self._bekannt.get(eltern)
        if namen is not None:
            return namen
        namen = {}
        pfad = self._ziel
        if pfad is not None:
            for teil in eltern.split("/"):
                if teil:
                    pfad = pfad / teil
            try:
                if pfad.is_dir():
                    for kind in sorted(pfad.iterdir()):
                        if kind.is_dir():
                            namen.setdefault(_ordner_schluessel(kind.name), kind.name)
            except OSError:
                pass
        self._bekannt[eltern] = namen
        return namen

    def waehle(
        self,
        eltern: str,
        roh: str,
        ersatz: str = PRESET_FALLBACK,
        reinigen: bool = True,
    ) -> str:
        """Waehlt den vorhandenen oder einen neuen, sauberen Ordnernamen."""
        sauber = (bereinige_ordner(roh) if reinigen else roh.strip()) or ersatz
        namen = self._vorhanden(eltern)
        schluessel = _ordner_schluessel(sauber)
        bekannt = namen.get(schluessel)
        if bekannt is not None:
            return bekannt
        namen[schluessel] = sauber
        return sauber


def preset_pfad(
    pfad: Path,
    plan: OrdnerPlan,
    hauptordner: str,
    wurzel: Optional[Path] = None,
) -> Tuple[str, str, str]:
    """Liefert (Basisordner ohne Hauptordner, Synthesizer, Kategorie)."""
    eltern = hauptordner
    eltern = "%s/%s" % (eltern, ORDNER_PRESETS) if eltern else ORDNER_PRESETS
    synth = bestimme_synth(pfad, wurzel)
    # Feste Synthesizer-Namen bleiben unveraendert (z. B. "Serum Presets").
    synth = plan.waehle(
        eltern, synth, reinigen=synth not in PRESET_SYNTHS.values()
    )
    # Presets bekommen nur einen Unterordner: den Synthesizer.
    return "%s/%s" % (ORDNER_PRESETS, synth), synth, synth


# ---------------------------------------------------------------------------
# MIDI-Patterns: Kategorien und Ordnernamen
# ---------------------------------------------------------------------------


def _punkte_midi(pfad: Path) -> Dict[str, float]:
    """Bewertet, wie gut eine MIDI-Datei zu den drei Kategorien passt."""
    text = _text_normalisieren(" ".join([pfad.stem] + list(pfad.parent.parts)))
    woerter = set(text.split())
    stiele = {_plural_stamm(wort) for wort in woerter}
    kompakt = text.replace(" ", "")
    punkte: Dict[str, float] = {}
    for kategorie, begriffe in MIDI_KATEGORIEN.items():
        treffer = 0
        for begriff in begriffe:
            if len(begriff) <= 2:
                if begriff in woerter:
                    treffer += 1
            elif begriff in woerter or begriff in stiele or begriff in kompakt:
                treffer += 1
        if treffer:
            punkte[kategorie] = 3.0 + 0.8 * (treffer - 1)
    return punkte


def bestimme_midi_kategorie(pfad: Path, wurzel: Optional[Path] = None) -> str:
    """Feste MIDI-Kategorie oder Name des urspruenglichen Ordners."""
    punkte = _punkte_midi(pfad)
    if punkte:
        bester = max(punkte, key=lambda name: punkte[name])
        if punkte[bester] >= PRESET_MINDESTPUNKTE:
            return bester
    for teil in reversed(_pfad_teile(pfad, wurzel)):
        if _bedeutender_kategorie_name(teil):
            return bereinige_ordner(teil)
    return PRESET_FALLBACK


def midi_pfad(
    pfad: Path,
    plan: OrdnerPlan,
    hauptordner: str,
    wurzel: Optional[Path] = None,
) -> str:
    """Alle MIDI-Dateien landen direkt in einem Ordner namens MIDI."""
    return ORDNER_MIDI


# ---------------------------------------------------------------------------
# Dateien sammeln, benennen und sortieren
# ---------------------------------------------------------------------------


@dataclass
class SortierEintrag:
    quelle: Path
    kategorie: str
    ordner: str          # Basisordner ohne DnB-Subgenre, z. B. "One-Shots/Kicks"
    hauptordner: str      # bereits aufgeloester Hauptordner ("" = keiner)
    dauer: float
    genre: str = ""        # Anzeige des Hauptordners, z. B. "Neuro"
    art: str = "sample"   # "sample" fuer Audio, "preset" fuer Presets, "midi" fuer MIDI
    synth: str = ""       # Synthesizer-Ordner bei Presets
    note: str = ""        # Noten-Ordner, z. B. "F#" (leer = kein Noten-Ordner)
    nicht_sortieren: bool = False   # Checkbox: beim Sortieren auslassen
    ziel_manuell: str = ""          # eigener Zielordner relativ zum Hauptziel


def ziel_ordner(eintrag: SortierEintrag) -> str:
    """Liefert den vollstaendigen Zielordner inklusive Hauptordner."""
    if eintrag.art == "midi":
        # Alle MIDI-Dateien sammelt ein einziger Ordner namens MIDI.
        return ORDNER_MIDI
    if eintrag.ziel_manuell.strip():
        return eintrag.ziel_manuell.strip().strip("/")
    if eintrag.hauptordner:
        return "%s/%s" % (eintrag.hauptordner, eintrag.ordner)
    return eintrag.ordner


def _ziel_teile(eintrag: SortierEintrag) -> Tuple[str, str]:
    """Trennt Hauptordner und restlichen Unterpfad fuer die Anzeige."""
    if eintrag.art == "midi":
        return ORDNER_MIDI, "–"
    if eintrag.ziel_manuell.strip():
        return "Manuell", eintrag.ziel_manuell.strip().strip("/") or "–"
    ordner = ziel_ordner(eintrag).strip("/")
    teile = [teil for teil in ordner.split("/") if teil]
    if not teile:
        return "–", "–"
    hauptordner = (
        ORDNER_DRUMKITS, ORDNER_BUILDUPS, ORDNER_ONESHOTS, ORDNER_LOOPS,
        ORDNER_PRESETS, ORDNER_MIDI
    )
    for nummer, teil in enumerate(teile):
        if teil in hauptordner:
            rest = "/".join(teile[nummer + 1 :])
            return teil, rest or "–"
    rest = "/".join(teile[1:])
    return teile[0], rest or "–"


def _hauptordner_anzeige(eintrag: SortierEintrag) -> str:
    """Zeigt Buildups, One-Shots, Loops, Synth Presets oder MIDI."""
    return _ziel_teile(eintrag)[0]


def _zielordner_anzeige(eintrag: SortierEintrag) -> str:
    """Zeigt den Unterpfad; ohne Unterordner den Ordnernamen selbst."""
    haupt, rest = _ziel_teile(eintrag)
    # Buildups hat keinen Unterordner: dort ist der Hauptordner das Ziel.
    if rest == "–":
        return haupt
    return rest


def _dauer_anzeige(dauer: float) -> str:
    """Formatiert die Samplelaenge mit vier Nachkommastellen."""
    return "%.4f s" % dauer


def _eintrag_sortierschluessel(eintrag: SortierEintrag) -> Tuple[str, str, str]:
    """Sortiert die Vorschau alphabetisch nach Zielordner und Dateiname.

    Drum-Kits bleiben als Block unter "K" zusammen, auch wenn der Kit-Name
    mit einem anderen Buchstaben beginnt; im Block zaehlt der Kit-Name.
    Ein manuell gewaehlter Zielordner bleibt dagegen an seiner Stelle.
    """
    ziel = _zielordner_anzeige(eintrag)
    if not eintrag.ziel_manuell.strip() and eintrag.kategorie == ORDNER_DRUMKITS:
        return ("kits", ziel.casefold(), eintrag.quelle.name.casefold())
    return (
        ziel.casefold(),
        _hauptordner_anzeige(eintrag).casefold(),
        eintrag.quelle.name.casefold(),
    )


def _genre_anzeige(eintrag: SortierEintrag) -> str:
    """Nur ein erkanntes bzw. eigenes Genre; kein Fallback-Text."""
    genre = eintrag.genre.strip()
    if not genre:
        return "–"
    if (
        eintrag.hauptordner == HAUPTORDNER_FALLBACK
        and genre == HAUPTORDNER_ANZEIGE_ALLGEMEIN
    ):
        return "–"
    return genre


def _ausschluss_pfad(ziel: Optional[Path]) -> Optional[Path]:
    """Loest den Zielordner auf: dort wird nie eingesammelt."""
    if ziel is None:
        return None
    try:
        return ziel.resolve()
    except OSError:
        return ziel


def _im_ausschluss(pfad: Path, ausschluss: Optional[Path]) -> bool:
    """True, wenn die Datei im Zielordner liegt."""
    if ausschluss is None:
        return False
    try:
        aufgeloest = pfad.resolve()
    except OSError:
        return False
    return aufgeloest == ausschluss or ausschluss in aufgeloest.parents


def sammle_dateien(quelle: Path, ziel: Optional[Path]) -> List[Path]:
    """Findet alle WAV-/AIFF-Dateien inklusive aller Unterordner."""
    ausschluss = _ausschluss_pfad(ziel)
    dateien: List[Path] = []
    for pfad in quelle.rglob("*"):
        try:
            if not pfad.is_file():
                continue
        except OSError:
            continue
        if pfad.suffix.lower() not in QUELL_ENDUNGEN:
            continue
        if _im_ausschluss(pfad, ausschluss):
            continue
        dateien.append(pfad)

    dateien.sort(key=lambda eintrag: str(eintrag).lower())
    return dateien


def sammle_presets(quelle: Path, ziel: Optional[Path]) -> List[Path]:
    """Findet alle Synthesizer-Presets inklusive aller Unterordner."""
    ausschluss = _ausschluss_pfad(ziel)
    dateien: List[Path] = []
    for pfad in quelle.rglob("*"):
        try:
            if not pfad.is_file():
                continue
        except OSError:
            continue
        if not ist_preset(pfad):
            continue
        if _im_ausschluss(pfad, ausschluss):
            continue
        dateien.append(pfad)

    dateien.sort(key=lambda eintrag: str(eintrag).lower())
    return dateien


def sammle_midi(quelle: Path, ziel: Optional[Path]) -> List[Path]:
    """Findet alle MIDI-Dateien (.mid, .midi) inklusive aller Unterordner."""
    ausschluss = _ausschluss_pfad(ziel)
    dateien: List[Path] = []
    for pfad in quelle.rglob("*"):
        try:
            if not pfad.is_file():
                continue
        except OSError:
            continue
        if pfad.suffix.lower() not in MIDI_ENDUNGEN:
            continue
        if _im_ausschluss(pfad, ausschluss):
            continue
        dateien.append(pfad)

    dateien.sort(key=lambda eintrag: str(eintrag).lower())
    return dateien


def sammle_alle(
    quelle: Path,
    ziel: Optional[Path],
    mit_samples: bool,
    mit_presets: bool,
    mit_midi: bool = False,
) -> Tuple[List[Path], List[Path], List[Path]]:
    """Sammelt je nach Auswahl Audio-Samples, Presets und/oder MIDI-Patterns."""
    samples = sammle_dateien(quelle, ziel) if mit_samples else []
    presets = sammle_presets(quelle, ziel) if mit_presets else []
    midis = sammle_midi(quelle, ziel) if mit_midi else []
    return samples, presets, midis


def zielname(quelle: Path) -> str:
    return quelle.stem + quelle.suffix


def freier_name(ordner: Path, name: str, belegt: Set[str]) -> str:
    """Haengt bei Bedarf _01, _02 ... an, damit nichts ueberschrieben wird."""
    stamm, endung = os.path.splitext(name)
    kandidat = name
    nummer = 1
    while True:
        schluessel = kandidat.lower()
        if schluessel not in belegt and not (ordner / kandidat).exists():
            belegt.add(schluessel)
            return kandidat
        kandidat = "%s_%02d%s" % (stamm, nummer, endung)
        nummer += 1


def sortiere_dateien(
    eintraege: Sequence[SortierEintrag],
    ziel: Path,
    verschieben: bool = False,
    melden: Optional[Callable[[dict], None]] = None,
) -> Tuple[int, int, List[str]]:
    """Kopiert oder verschiebt alle Eintraege nach ``ziel``.

    Laeuft ohne Fenster, damit sich der Sortierlauf testen laesst. Liefert
    ``(erledigt, bereits, fehler)``: sortierte Dateien, uebersprungene
    Duplikate und gesammelte Fehlermeldungen.
    """
    fehlerliste: List[str] = []
    belegt: Dict[str, Set[str]] = {}
    erledigt = 0
    bereits = 0
    gesamt = len(eintraege)

    for nummer, eintrag in enumerate(eintraege, 1):
        if eintrag.nicht_sortieren:
            continue
        try:
            zielordner = ziel / ziel_ordner(eintrag)
            zielordner.mkdir(parents=True, exist_ok=True)
            schluessel = str(zielordner).lower()
            namen = belegt.setdefault(schluessel, set())
            name = zielname(eintrag.quelle)
            if not verschieben:
                vorhanden = zielordner / name
                # Nur identische Inhalte ueberspringen: gleicher Name
                # und gleiche Groesse allein koennen verschiedene
                # Dateien sein und wuerden sonst still verloren gehen.
                if dateien_identisch(eintrag.quelle, vorhanden):
                    bereits += 1
                    continue
            name = freier_name(zielordner, name, namen)
            zielpfad = zielordner / name

            if verschieben:
                shutil.move(str(eintrag.quelle), str(zielpfad))
            else:
                shutil.copy2(str(eintrag.quelle), str(zielpfad))
            erledigt += 1
        except Exception as ausnahme:
            fehlerliste.append("%s: %s" % (eintrag.quelle.name, ausnahme))

        if melden is not None and (nummer % 5 == 0 or nummer == gesamt):
            melden(
                {
                    "art": "status",
                    "text": t("sortiere", n=nummer, gesamt=gesamt),
                }
            )
            melden({"art": "fortschritt", "wert": nummer / float(gesamt)})

    return erledigt, bereits, fehlerliste


def analysiere_alle(
    dateien: Sequence[Path],
    presets: Sequence[Path],
    melde: Callable[[dict], None],
    plan: Optional[OrdnerPlan] = None,
    haupt_modus: int = HAUPTORDNER_AUTO,
    wurzel: Optional[Path] = None,
    mit_note: bool = False,
    alle_audio: bool = False,
    midis: Sequence[Path] = (),
    eigene: Sequence[str] = (),
) -> Tuple[List[SortierEintrag], List[str]]:
    """Analysiert Audio-Samples, Presets und MIDI-Patterns zu Sortiervorschlaegen."""
    eintraege: List[SortierEintrag] = []
    fehler: List[str] = []
    gesamt = len(dateien) + len(presets) + len(midis)
    if gesamt == 0:
        return eintraege, fehler
    if plan is None:
        plan = OrdnerPlan(None)

    nummer = 0
    for pfad in dateien:
        nummer += 1
        try:
            merkmale = analysiere(pfad)
            kategorie, ordner = klassifiziere(pfad, merkmale)
            haupt, genre = hauptordner_waehlen(
                pfad, haupt_modus, eigene, plan, wurzel, merkmale
            )
            note = ""
            if mit_note:
                note = bestimme_note(pfad, kategorie, alle_audio)
                if note:
                    ordner = "%s/%s" % (ordner, note)
            eintraege.append(
                SortierEintrag(
                    pfad,
                    kategorie,
                    ordner,
                    haupt,
                    merkmale.dauer,
                    genre,
                    "sample",
                    "",
                    note,
                )
            )
        except Exception as ausnahme:
            fehler.append("%s: %s" % (pfad.name, ausnahme))

        if nummer % 5 == 0 or nummer == gesamt:
            melde({"art": "status", "text": t("analysiere", n=nummer, gesamt=gesamt)})
            melde({"art": "fortschritt", "wert": nummer / float(gesamt)})

    for pfad in midis:
        nummer += 1
        try:
            familie, subgenre = erkenne_genre_teile(pfad)
            genre = "%s / %s" % (familie, subgenre) if subgenre else familie
            # MIDI-Dateien bekommen keinen Genre-Ordner: nur "MIDI".
            ordner = midi_pfad(pfad, plan, "", wurzel)
            eintraege.append(
                SortierEintrag(
                    pfad, "Midi-Pattern", ordner, "", 0.0, genre, "midi"
                )
            )
        except Exception as ausnahme:
            fehler.append("%s: %s" % (pfad.name, ausnahme))

        if nummer % 5 == 0 or nummer == gesamt:
            melde({"art": "status", "text": t("analysiere", n=nummer, gesamt=gesamt)})
            melde({"art": "fortschritt", "wert": nummer / float(gesamt)})

    for pfad in presets:
        nummer += 1
        try:
            haupt, genre = hauptordner_waehlen(
                pfad, haupt_modus, eigene, plan, wurzel
            )
            ordner, synth, kategorie = preset_pfad(pfad, plan, haupt, wurzel)
            eintraege.append(
                SortierEintrag(
                    pfad, kategorie, ordner, haupt, 0.0, genre, "preset", synth
                )
            )
        except Exception as ausnahme:
            fehler.append("%s: %s" % (pfad.name, ausnahme))

        if nummer % 5 == 0 or nummer == gesamt:
            melde({"art": "status", "text": t("analysiere", n=nummer, gesamt=gesamt)})
            melde({"art": "fortschritt", "wert": nummer / float(gesamt)})

    return eintraege, fehler


# ---------------------------------------------------------------------------
# Benutzeroberflaeche
# ---------------------------------------------------------------------------


def _spaltenmasse_fuer(
    schrift: "tkfont.Font",
) -> Tuple[int, Dict[str, int], Dict[str, int]]:
    """Berechnet Samplelaenge, Mindestbreiten und Wunschbreiten."""
    mindest: Dict[str, int] = {}
    for spalte, schluessel in TABELLE_SPALTEN[:-1]:
        mindest[spalte] = (
            int(schrift.measure(t(schluessel))) + TABELLE_KOPF_PLATZ
        )
    # "Samplelaenge" passt exakt zu Ueberschrift oder "000.0000 s".
    dauer = max(
        int(schrift.measure(t("spalte_dauer"))),
        int(schrift.measure(TABELLE_DAUER_WERT)),
    ) + TABELLE_DAUER_PLATZ
    # Die Checkbox bleibt immer schmal und bekommt keinen zusaetzlichen Platz.
    mindest["behalten"] = TABELLE_BEHALTEN_BREITE
    ziel: Dict[str, int] = {}
    for spalte, _schluessel in TABELLE_SPALTEN[:-1]:
        ziel[spalte] = max(TABELLE_START[spalte], mindest[spalte])
    ziel["behalten"] = TABELLE_BEHALTEN_BREITE
    return dauer, mindest, ziel


def _zug_breiten_fuer(
    start: Dict[str, int],
    mindest: Dict[str, int],
    links: str,
    rechts: str,
    dx: int,
) -> Tuple[int, int]:
    """Begrenzt das Ziehen auf die Mindestbreiten der beiden Spalten."""
    dx = max(mindest[links] - start[links], dx)
    dx = min(start[rechts] - mindest[rechts], dx)
    return start[links] + dx, start[rechts] - dx


def _breiten_verteilen(
    gewichte: Dict[str, float], gesamt: int, mindest: Dict[str, int]
) -> Dict[str, int]:
    """Verteilt die Breite proportional und haelt die Mindestbreiten ein."""
    ergebnis: Dict[str, int] = {}
    frei = {spalte: max(1.0, float(wert)) for spalte, wert in gewichte.items()}
    klein = dict(mindest)
    summe_klein = sum(klein[spalte] for spalte in frei)
    if summe_klein > gesamt:
        faktor = gesamt / float(summe_klein)
        klein = {
            spalte: max(30, int(klein[spalte] * faktor)) for spalte in frei
        }
    rest = gesamt
    while frei:
        summe = sum(frei[spalte] for spalte in frei)
        gesetzt = False
        for spalte in list(frei):
            wert = int(round(rest * frei[spalte] / summe))
            if wert < klein[spalte]:
                ergebnis[spalte] = klein[spalte]
                rest -= klein[spalte]
                del frei[spalte]
                gesetzt = True
        if gesetzt:
            continue
        vorlaeufig = {}
        for spalte in frei:
            vorlaeufig[spalte] = max(
                klein[spalte], int(round(rest * frei[spalte] / summe))
            )
        differenz = rest - sum(vorlaeufig.values())
        if differenz:
            ziel = max(frei, key=lambda spalte: frei[spalte])
            vorlaeufig[ziel] = max(klein[ziel], vorlaeufig[ziel] + differenz)
        ergebnis.update(vorlaeufig)
        frei = {}
    return ergebnis


def _arbeitsflaeche(bildschirm_breite: int, bildschirm_hoehe: int) -> Tuple[int, int, int, int]:
    """Sichtbarer Bildschirmbereich (x, y, Breite, Hoehe) ohne Taskleiste."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            bereich = wintypes.RECT()
            erfolg = ctypes.windll.user32.SystemParametersInfoW(
                0x0030, 0, ctypes.byref(bereich), 0
            )
            if erfolg:
                return (
                    int(bereich.left),
                    int(bereich.top),
                    max(1, int(bereich.right - bereich.left)),
                    max(1, int(bereich.bottom - bereich.top)),
                )
        except Exception:
            pass
    return (0, 0, max(1, bildschirm_breite), max(1, bildschirm_hoehe - 80))


def _zeit_text(sekunden: float) -> str:
    """Formatiert Sekunden als m:ss fuer die Player-Zeitanzeige."""
    gesamt = max(0, int(sekunden + 0.5))
    return "%d:%02d" % (gesamt // 60, gesamt % 60)


class MiniPlayer:
    """Kleine Audio-Vorschau fuer WAV/AIFF - Wiedergabe im Hintergrund."""

    BLOCK = 1024

    def __init__(self) -> None:
        self._datei = None
        self._strom = None
        self._sperre = threading.Lock()
        self._laeuft = False
        self._ende = False
        self._gelesen = 0
        self._rate = 44100
        self._dauer = 0.0
        self._lautstaerke = 0.8

    @staticmethod
    def verfuegbar() -> bool:
        return sd is not None and sf is not None

    @property
    def laeuft(self) -> bool:
        return self._laeuft

    @property
    def dauer(self) -> float:
        return self._dauer

    def position(self) -> float:
        """Aktuelle Position in Sekunden (leicht vorgeeilt durch Puffer)."""
        if not self._laeuft or self._rate <= 0:
            return 0.0
        return min(self._dauer, self._gelesen / float(self._rate))

    def beendet(self) -> bool:
        """True, wenn die Datei im Hintergrund zu Ende gespielt wurde."""
        return self._laeuft and self._ende

    def lautstaerke_setzen(self, wert: float) -> None:
        with self._sperre:
            self._lautstaerke = max(0.0, min(1.0, float(wert)))

    def starten(self, pfad: Path) -> bool:
        """Startet die Wiedergabe einer Datei; True bei Erfolg."""
        self.stoppen()
        if not self.verfuegbar():
            return False
        try:
            datei = sf.SoundFile(str(pfad))
            rate = int(datei.samplerate)
            kanaele = max(1, int(datei.channels))
            strom = sd.OutputStream(
                samplerate=rate,
                channels=kanaele,
                dtype="float32",
                blocksize=self.BLOCK,
                callback=self._rueckruf,
            )
        except Exception:
            return False
        with self._sperre:
            self._datei = datei
            self._strom = strom
            self._rate = rate
            self._dauer = len(datei) / float(rate)
            self._gelesen = 0
            self._ende = False
            self._laeuft = True
        try:
            strom.start()
        except Exception:
            self.stoppen()
            return False
        return True

    def stoppen(self) -> None:
        """Stoppt die Wiedergabe und gibt die Datei wieder frei."""
        strom = self._strom
        self._strom = None
        with self._sperre:
            self._laeuft = False
            self._ende = False
        if strom is not None:
            for aktion in (strom.abort, strom.close):
                try:
                    aktion()
                except Exception:
                    pass
        with self._sperre:
            datei = self._datei
            self._datei = None
            if datei is not None:
                try:
                    datei.close()
                except Exception:
                    pass
        self._gelesen = 0
        self._dauer = 0.0

    def _rueckruf(self, ausgabe, anzahl, _zeit, _status) -> None:
        """Liest im PortAudio-Thread die naechsten Bloecke (Numpy, GUI bleibt frei)."""
        with self._sperre:
            datei = self._datei
            if datei is None or not self._laeuft:
                ausgabe.fill(0.0)
                return
            try:
                daten = datei.read(anzahl, dtype="float32")
            except Exception:
                ausgabe.fill(0.0)
                self._ende = True
                return
            if len(daten) < anzahl:
                ausgabe[: len(daten)] = daten * self._lautstaerke
                ausgabe[len(daten):].fill(0.0)
                self._ende = True
            else:
                ausgabe[:] = daten * self._lautstaerke
            self._gelesen += len(daten)


def _pdf_schriften_ordner() -> Path:
    """Systemordner mit PDF-tauglichen Schriftdateien je Betriebssystem."""
    if sys.platform == "win32":
        return Path(r"C:\Windows\Fonts")
    if sys.platform == "darwin":
        for ordner in (
            Path("/System/Library/Fonts/Supplemental"),
            Path("/Library/Fonts"),
            Path("/System/Library/Fonts"),
        ):
            if ordner.is_dir():
                return ordner
        return Path("/System/Library/Fonts")
    for ordner in (
        Path("/usr/share/fonts/truetype/liberation"),
        Path("/usr/share/fonts/truetype/dejavu"),
        Path("/usr/share/fonts"),
    ):
        if ordner.is_dir():
            return ordner
    return Path("/usr/share/fonts")


def vorschau_pdf_schreiben(
    ziel: Path, eintraege: Sequence[SortierEintrag]
) -> None:
    """Schreibt die aktuelle Vorschau als mehrseitiges A4-Querformat-PDF."""
    from html import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (
        Image as PdfBild,
        LongTable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        TableStyle,
    )

    schrift, schrift_fett = "Helvetica", "Helvetica-Bold"
    schriften = _pdf_schriften_ordner()

    def registriere(
        name: str, datei: Path, subfont: Optional[int] = None
    ) -> bool:
        if not datei.is_file():
            return False
        if name in pdfmetrics.getRegisteredFontNames():
            return True
        try:
            if subfont is None:
                schriftart = TTFont(name, str(datei))
            else:
                schriftart = TTFont(name, str(datei), subfontIndex=subfont)
            pdfmetrics.registerFont(schriftart)
            return True
        except Exception:
            return False

    def registriere_aus(
        name: str, kandidaten: Sequence[Tuple[Path, Optional[int]]]
    ) -> bool:
        """Nimmt die erste Schriftdatei, die sich registrieren laesst."""
        for datei, subfont in kandidaten:
            if registriere(name, datei, subfont):
                return True
        return False

    # Windows: Arial in C:\Windows\Fonts. macOS: Arial in Supplemental.
    # Linux: Liberation oder DejaVu. Fehlt alles, bleibt Helvetica.
    if registriere_aus(
        "SampleArial",
        [
            (schriften / "arial.ttf", None),
            (Path("/System/Library/Fonts/Supplemental/Arial.ttf"), None),
            (Path("/Library/Fonts/Arial.ttf"), None),
            (
                Path(
                    "/usr/share/fonts/truetype/liberation/"
                    "LiberationSans-Regular.ttf"
                ),
                None,
            ),
            (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), None),
        ],
    ) and registriere_aus(
        "SampleArial-Bold",
        [
            (schriften / "arialbd.ttf", None),
            (Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"), None),
            (Path("/Library/Fonts/Arial Bold.ttf"), None),
            (
                Path(
                    "/usr/share/fonts/truetype/liberation/"
                    "LiberationSans-Bold.ttf"
                ),
                None,
            ),
            (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"), None),
        ],
    ):
        schrift = "SampleArial"
        schrift_fett = "SampleArial-Bold"

    # macOS: Arial Unicode deckt Chinesisch, Japanisch und Devanagari ab,
    # Koreanisch kommt aus Apple SD Gothic Neo. Fehlt alles, bleibt die
    # lateinische Grundschrift - das PDF bleibt in jedem Fall lesbar.
    schrift_cjk = (
        "SampleChinese"
        if registriere_aus(
            "SampleChinese",
            [
                (schriften / "msyh.ttc", 0),
                (
                    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
                    None,
                ),
                (Path("/Library/Fonts/Arial Unicode.ttf"), None),
                (
                    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
                    0,
                ),
            ],
        )
        else schrift
    )
    schrift_japanisch = (
        "SampleJapanese"
        if registriere_aus(
            "SampleJapanese",
            [
                (schriften / "NotoSansJP-Regular.ttf", None),
                (schriften / "YuGothM.ttc", 0),
                (
                    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
                    None,
                ),
                (Path("/Library/Fonts/Arial Unicode.ttf"), None),
            ],
        )
        else schrift
    )
    schrift_koreanisch = (
        "SampleKorean"
        if registriere_aus(
            "SampleKorean",
            [
                (schriften / "malgun.ttf", None),
                (Path("/System/Library/Fonts/AppleSDGothicNeo.ttc"), 0),
                (
                    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
                    None,
                ),
            ],
        )
        else schrift
    )
    schrift_devanagari = (
        "SampleDevanagari"
        if registriere_aus(
            "SampleDevanagari",
            [
                (schriften / "Nirmala.ttc", 0),
                (
                    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
                    None,
                ),
                (Path("/Library/Fonts/Arial Unicode.ttf"), None),
                (
                    Path(
                        "/usr/share/fonts/truetype/noto/"
                        "NotoSansDevanagari-Regular.ttf"
                    ),
                    None,
                ),
            ],
        )
        else schrift
    )

    def schrift_fuer(zeichen: str) -> str:
        """Waehlt fuer jedes Zeichen eine Schrift mit passender Abdeckung."""
        code = ord(zeichen)
        if 0x0900 <= code <= 0x097F:
            return schrift_devanagari
        if 0x3040 <= code <= 0x30FF or 0x31F0 <= code <= 0x31FF:
            return schrift_japanisch
        if 0xAC00 <= code <= 0xD7AF or 0x1100 <= code <= 0x11FF:
            return schrift_koreanisch
        if 0x3130 <= code <= 0x318F:
            return schrift_koreanisch
        if 0x3400 <= code <= 0x4DBF or 0x4E00 <= code <= 0x9FFF:
            if SPRACHE.startswith("Japanisch"):
                return schrift_japanisch
            if SPRACHE.startswith("Koreanisch"):
                return schrift_koreanisch
            return schrift_cjk
        if 0xF900 <= code <= 0xFAFF:
            return schrift_cjk
        if 0x3000 <= code <= 0x303F or 0xFF00 <= code <= 0xFFEF:
            if SPRACHE.startswith("Japanisch"):
                return schrift_japanisch
            if SPRACHE.startswith("Koreanisch"):
                return schrift_koreanisch
            return schrift_cjk
        return schrift

    def rtl_sichtbar(text: object) -> str:
        """Bereitet arabische und hebraeische Texte fuer die Anzeige auf."""
        wert = str(text)
        if not any(
            "\u0590" <= zeichen <= "\u05ff"
            or "\u0600" <= zeichen <= "\u06ff"
            for zeichen in wert
        ):
            return wert
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display

            return get_display(arabic_reshaper.reshape(wert))
        except Exception:
            return wert

    def schrift_markup(text: object, basis: str) -> str:
        """Setzt Schriftwechsel fuer CJK, Devanagari, RTL und gemischte Namen."""
        teile: List[str] = []
        offen: Optional[str] = None
        for zeichen in rtl_sichtbar(text):
            schriftart = basis if zeichen == "\n" else schrift_fuer(zeichen)
            if schriftart != offen:
                if offen is not None:
                    teile.append("</font>")
                if schriftart != basis:
                    teile.append('<font name="%s">' % schriftart)
                    offen = schriftart
                else:
                    offen = None
            if zeichen == "\n":
                teile.append("<br/>")
            else:
                teile.append(escape(zeichen))
        if offen is not None:
            teile.append("</font>")
        return "".join(teile)

    def schrift_fuer_text(text: object, basis: str) -> str:
        """Eine Schrift fuer kurze Texte wie die lokalisierte Seitenzahl."""
        for zeichen in rtl_sichtbar(text):
            schriftart = schrift_fuer(zeichen)
            if schriftart != basis:
                return schriftart
        return basis

    zellen_stil = ParagraphStyle(
        "VorschauZelle",
        fontName=schrift,
        fontSize=7.2,
        leading=9.0,
        textColor=colors.HexColor("#20242b"),
        splitLongWords=1,
    )
    kopf_stil = ParagraphStyle(
        "VorschauKopf",
        parent=zellen_stil,
        fontName=schrift_fett,
        fontSize=7.4,
        leading=9.0,
        textColor=colors.white,
    )
    titel_stil = ParagraphStyle(
        "VorschauTitel",
        fontName=schrift_fett,
        fontSize=18,
        leading=21,
        textColor=colors.HexColor("#1b2a41"),
    )
    info_stil = ParagraphStyle(
        "VorschauInfo",
        fontName=schrift,
        fontSize=9.5,
        leading=12.0,
        textColor=colors.HexColor("#475467"),
    )

    def zelle(
        text: object, stil: ParagraphStyle = zellen_stil
    ) -> Paragraph:
        return Paragraph(
            schrift_markup(text, stil.fontName), stil
        )

    from datetime import datetime

    datum = datetime.now().strftime("%d.%m.%Y")
    seitenbreite, seitenhoehe = landscape(A4)
    rand = 24
    inhalt_breite = seitenbreite - 2 * rand
    # Dateiname bis zur Seitenmitte, Zielordner bis drei Viertel der
    # Seitenbreite. Die Genre-Trennlinie links (neben dem "G") liegt eine
    # halbe Genrebreite weiter links; die Samplelaenge ist etwas schmaler
    # als zuvor, der gewonnene Platz geht an Genre.
    mitte = seitenbreite * 0.50
    dreiviertel = seitenbreite * 0.75
    rest = (seitenbreite - rand) - dreiviertel
    genre_breite = rest * 0.50
    versatz = genre_breite * 0.50
    dauer_breite = genre_breite - 20.0
    genre_start = dreiviertel - versatz
    spaltenbreiten = [
        mitte - rand,
        genre_start - mitte,
        (seitenbreite - rand) - genre_start - dauer_breite,
        dauer_breite,
    ]
    kopf = [
        zelle(t(schluessel), kopf_stil)
        for _spalte, schluessel in PDF_SPALTEN
    ]
    daten = [kopf]

    for eintrag in eintraege:
        if eintrag.art == "preset":
            dauer = t("preset_anzeige", synth=eintrag.synth.replace("_", " "))
        elif eintrag.art == "midi":
            dauer = t("midi_anzeige")
        else:
            dauer = _dauer_anzeige(eintrag.dauer)
        daten.append(
            [
                zelle(eintrag.quelle.name),
                zelle(_zielordner_anzeige(eintrag)),
                zelle(_genre_anzeige(eintrag)),
                zelle(dauer),
            ]
        )

    tabelle = LongTable(
        daten,
        colWidths=spaltenbreiten,
        repeatRows=1,
        splitByRow=1,
        hAlign="LEFT",
    )
    tabelle.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1b2a41")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (-1, 1), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b8bec8")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f7")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )

    story: List[object] = []
    logo_pfad = ressourcen_pfad(LOGO_DATEI)
    # Neben dem Logo genuegt die Ueberschrift "Vorschau".
    titel = Paragraph(
        schrift_markup(t("pdf_titel"), schrift_fett),
        titel_stil,
    )
    if logo_pfad.is_file():
        try:
            from PIL import Image as PilBild

            with PilBild.open(logo_pfad) as bild:
                bild_breite, bild_hoehe = bild.size
            max_breite, max_hoehe = 170.0, 58.0
            faktor = min(max_breite / bild_breite, max_hoehe / bild_hoehe, 1.0)
            logo = PdfBild(
                str(logo_pfad),
                width=bild_breite * faktor,
                height=bild_hoehe * faktor,
            )
            kopf_tabelle = LongTable(
                [[logo, titel]],
                colWidths=[190.0, inhalt_breite - 190.0],
            )
            kopf_tabelle.setStyle(
                TableStyle(
                    [
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                        ("TOPPADDING", (0, 0), (-1, -1), 0),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ]
                )
            )
            story.append(kopf_tabelle)
        except Exception:
            story.append(titel)
    else:
        story.append(titel)
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            schrift_markup(t("pdf_datum", datum=datum), schrift),
            info_stil,
        )
    )
    story.append(
        Paragraph(
            schrift_markup(
                t(
                    "pdf_zusammenfassung",
                    n=len(eintraege),
                    datum=datum,
                ),
                schrift,
            ),
            info_stil,
        )
    )
    story.append(Spacer(1, 10))
    story.append(tabelle)

    from reportlab.pdfgen import canvas as pdfcanvas

    class SeitenZahlCanvas(pdfcanvas.Canvas):
        """Zeichnet die Fusszeile erst nach dem letzten Seitenumbruch."""

        def __init__(self, *argumente: object, **werte: object) -> None:
            pdfcanvas.Canvas.__init__(self, *argumente, **werte)
            self._seiten_zustaende: List[dict] = []

        def showPage(self) -> None:
            self._seiten_zustaende.append(dict(self.__dict__))
            self._startPage()

        def save(self) -> None:
            gesamt = len(self._seiten_zustaende)
            for zustand in self._seiten_zustaende:
                self.__dict__.update(zustand)
                self._seitenzahl(gesamt)
                pdfcanvas.Canvas.showPage(self)
            pdfcanvas.Canvas.save(self)

        def _seitenzahl(self, gesamt: int) -> None:
            try:
                self.saveState()
                fuss = rtl_sichtbar(
                    t(
                        "pdf_seite",
                        seite=self._pageNumber,
                        gesamt=gesamt,
                    )
                )
                self.setFont(schrift_fuer_text(fuss, schrift), 8.5)
                self.setFillColor(colors.HexColor("#667085"))
                self.drawCentredString(
                    seitenbreite / 2.0,
                    13 * mm,
                    fuss,
                )
                self.restoreState()
            except Exception:
                pass

    dokument = SimpleDocTemplate(
        str(ziel),
        pagesize=(seitenbreite, seitenhoehe),
        leftMargin=rand,
        rightMargin=rand,
        topMargin=22,
        bottomMargin=30,
        title="%s – %s" % (PROGRAMM_NAME, t("pdf_titel")),
        author=PROGRAMM_NAME,
    )
    dokument.build(story, canvasmaker=SeitenZahlCanvas)


class RunderKnopf(tk.Canvas):
    """Perfekt kreisrunder Metall-Button mit gedrehtem Plus und Doppelklick-Reset."""

    DURCHMESSER = 42
    ECKENRADIUS = 21
    ARM = 0.29
    STRICH = 0.075

    SILBER = ("#CFD3DA", "#F2F4F8", "#8E949E")
    SILBER_HOVER = ("#E3E6EC", "#FFFFFF", "#A8AEB8")
    GOLD = ("#D4AF37", "#F5DC82", "#8A6B1F")
    GOLD_HOVER = ("#E6C34A", "#FFF2B0", "#A8862A")

    def __init__(self, master: object, befehl: Callable[[], None]) -> None:
        super().__init__(
            master,
            width=self.DURCHMESSER,
            height=self.DURCHMESSER,
            bg="#0B0B0D",
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._befehl = befehl
        self._gold = False
        self._hover = False
        self._bilder: Dict[Tuple[bool, bool], object] = {}
        self._texturen_erzeugen()
        self._kreis = self.create_oval(
            1,
            1,
            self.DURCHMESSER - 1,
            self.DURCHMESSER - 1,
            fill=self.SILBER[0],
            outline=self.SILBER[1],
            width=1,
        )
        self._bild = None
        if self._bilder:
            self._bild = self.create_image(0, 0, anchor="nw")
        # Ohne Textur (z. B. ohne Pillow) bleibt das Plus als Linien sichtbar.
        self._kreuz: List[int] = []
        if not self._bilder:
            self._kreuz_zeichnen()
        self.bind("<Double-1>", self._doppelklick)
        self.bind("<Enter>", self._hover_ein)
        self.bind("<Leave>", self._hover_aus)
        self._bild_zeigen()

    def set_gold(self, gold: bool) -> None:
        """Wechselt zwischen poliertem Silber und Champagner-Gold."""
        gold = bool(gold)
        if gold != self._gold:
            self._gold = gold
            self._bild_zeigen()

    def _farben(self) -> Tuple[str, str, str]:
        if self._gold:
            return self.GOLD_HOVER if self._hover else self.GOLD
        return self.SILBER_HOVER if self._hover else self.SILBER

    def _bild_zeigen(self) -> None:
        farben = self._farben()
        bild = self._bilder.get((self._gold, self._hover))
        if bild is not None and self._bild is not None:
            self.itemconfigure(self._bild, image=bild, state="normal")
            self.itemconfigure(self._kreis, state="hidden")
            return
        if self._bild is not None:
            self.itemconfigure(self._bild, state="hidden")
        self.itemconfigure(
            self._kreis,
            state="normal",
            fill=farben[0],
            outline=farben[1],
        )

    def _kreuz_zeichnen(self) -> None:
        """Zeichnet das um 45 Grad gedrehte Plus ohne Pillow als Linien."""
        mitte = self.DURCHMESSER / 2
        arm = self.DURCHMESSER * self.ARM / math.sqrt(2)
        breite = max(2, int(round(self.DURCHMESSER * self.STRICH)))
        for x1, y1, x2, y2 in (
            (mitte - arm, mitte - arm, mitte + arm, mitte + arm),
            (mitte - arm, mitte + arm, mitte + arm, mitte - arm),
        ):
            self._kreuz.append(
                self.create_line(
                    x1,
                    y1,
                    x2,
                    y2,
                    fill="#111114",
                    width=breite,
                    capstyle="round",
                )
            )

    def _hover_ein(self, _ereignis: object = None) -> None:
        self._hover = True
        self._bild_zeigen()

    def _hover_aus(self, _ereignis: object = None) -> None:
        self._hover = False
        self._bild_zeigen()

    def _doppelklick(self, _ereignis: object = None) -> str:
        self._befehl()
        return "break"

    def _texturen_erzeugen(self) -> None:
        if Image is None or ImageDraw is None or ImageTk is None:
            return
        for gold in (False, True):
            for hover in (False, True):
                try:
                    self._bilder[(gold, hover)] = ImageTk.PhotoImage(
                        self._textur(gold, hover)
                    )
                except Exception:
                    self._bilder = {}
                    return

    @classmethod
    def _textur(cls, gold: bool, hover: bool) -> object:
        """Kreisrunde Spiegelmetall-Textur mit gedrehtem Plus (4x ueberabgetastet)."""
        groesse = 168
        radius = groesse / 2 - 4
        if gold:
            basis, ring, rand = cls.GOLD_HOVER if hover else cls.GOLD
        else:
            basis, ring, rand = (
                cls.SILBER_HOVER if hover else cls.SILBER
            )
        hell = cls._rgb("#FFFFFF" if hover else ring)
        basis_rgb = cls._rgb(basis)
        ring_rgb = cls._rgb(ring)
        rand_rgb = cls._rgb(rand)
        bild = Image.new("RGBA", (groesse, groesse), (0, 0, 0, 0))
        pixel = bild.load()
        mitte = groesse / 2
        hx, hy = groesse * 0.36, groesse * 0.31
        for y in range(groesse):
            for x in range(groesse):
                dx = x - mitte
                dy = y - mitte
                if dx * dx + dy * dy > radius * radius:
                    continue
                d = math.hypot(x - hx, y - hy) / (radius * 1.45)
                d = min(1.0, d)
                if d < 0.58:
                    farbe = cls._mischen(hell, basis_rgb, d / 0.58)
                else:
                    farbe = cls._mischen(
                        basis_rgb, rand_rgb, (d - 0.58) / 0.42
                    )
                pixel[x, y] = (farbe[0], farbe[1], farbe[2], 255)
        zeichnen = ImageDraw.Draw(bild)
        zeichnen.ellipse(
            (4, 4, groesse - 5, groesse - 5),
            outline=ring_rgb,
            width=6 if hover else 4,
        )
        # Exakt 45 Grad: beide Striche laufen diagonal durch die Mitte.
        arm = groesse * cls.ARM / math.sqrt(2)
        breite = max(2, int(round(groesse * cls.STRICH)))
        for x1, y1, x2, y2 in (
            (mitte - arm, mitte - arm, mitte + arm, mitte + arm),
            (mitte - arm, mitte + arm, mitte + arm, mitte - arm),
        ):
            zeichnen.line(
                (x1, y1, x2, y2), fill="#111114", width=breite
            )
            # Runde Enden wie bei einem gefraesten Metallzeichen.
            for px, py in ((x1, y1), (x2, y2)):
                zeichnen.ellipse(
                    (
                        px - breite / 2,
                        py - breite / 2,
                        px + breite / 2,
                        py + breite / 2,
                    ),
                    fill="#111114",
                )
        return bild.resize(
            (cls.DURCHMESSER, cls.DURCHMESSER), Image.LANCZOS
        )

    @staticmethod
    def _rgb(wert: str) -> Tuple[int, int, int]:
        return tuple(int(wert[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]

    @staticmethod
    def _mischen(
        a: Tuple[int, int, int], b: Tuple[int, int, int], t: float
    ) -> Tuple[int, int, int]:
        return (
            int(round(a[0] + (b[0] - a[0]) * t)),
            int(round(a[1] + (b[1] - a[1]) * t)),
            int(round(a[2] + (b[2] - a[2]) * t)),
        )


class HilfeFenster(ctk.CTkToplevel):

    """Scrollbares, bebildertes Benutzerhandbuch im Dark-Mode."""

    def __init__(self, master: "SampleOrganizer") -> None:
        super().__init__(master)
        # Erst vollstaendig transparent aufbauen: kein withdraw/deiconify
        # und kein sichtbares Zwischenbild beim ersten Oeffnen.
        self.attributes("-alpha", 0.0)
        self._master = master
        self._titel_labels: List[Tuple[ctk.CTkLabel, str, int]] = []
        self._toc_labels: List[Tuple[ctk.CTkLabel, str, int]] = []
        self._abschnitt_labels: Dict[int, ctk.CTkLabel] = {}
        self._text_labels: List[Tuple[ctk.CTkLabel, str]] = []
        self._bilder: List[ctk.CTkImage] = []
        self._titel_bilder: List[ctk.CTkImage] = []
        self._hilfe_ueberschrift: Optional[ctk.CTkLabel] = None
        self._credits_label: Optional[ctk.CTkLabel] = None
        self._mitte_breite = 0
        self._fenster_breite_soll = HILFE_BREITE
        self._breite_auftrag: Optional[str] = None
        self._anzeige_auftrag: Optional[str] = None
        self._letzte_fensterbreite = 0
        self._bild_quellen: List[Tuple[ctk.CTkLabel, object]] = []
        self._schrift_gross = False
        self._schrift_text_klein = ctk.CTkFont(family="Arial", size=16)
        self._schrift_text_gross = ctk.CTkFont(family="Arial", size=18)
        self._schrift_titel_klein = ctk.CTkFont(
            family="Arial", size=20, weight="bold"
        )
        self._schrift_titel_gross = ctk.CTkFont(
            family="Arial", size=22, weight="bold"
        )

        self.title(PROGRAMM_NAME + " - " + t("hilfe_titel"))
        self.configure(fg_color="#0B0B0D")
        self.resizable(True, True)
        self.minsize(640, 480)
        master._fenster_icon(self)
        self._platzieren()

        rahmen = ctk.CTkFrame(self, fg_color="transparent")
        rahmen.pack(fill="both", expand=True, padx=16, pady=(16, 8))

        self._inhalt = ctk.CTkScrollableFrame(
            rahmen, fg_color="#131317", corner_radius=12
        )
        self._inhalt.pack(fill="both", expand=True)

        # Gemeinsamer, zentrierter Inhalts-Container fuer alle Elemente.
        self._mitte = ctk.CTkFrame(self._inhalt, fg_color="transparent")
        self._mitte.pack(anchor="center", pady=(2, 0))

        # Titel-Sektion ganz oben: Logo, Hauptueberschrift, Trennlinie.
        kopf = ctk.CTkFrame(self._mitte, fg_color="transparent")
        kopf.pack(fill="x", pady=(2, 0))
        logo = self._titelbild_laden(
            ressourcen_pfad(HILFE_LOGO), HILFE_LOGO_BREITE
        )
        if logo is not None:
            ctk.CTkLabel(kopf, text="", image=logo, anchor="center").pack(
                anchor="center", pady=(4, 8)
            )
        self._hilfe_ueberschrift = ctk.CTkLabel(
            kopf,
            text=t("hilfe_titel"),
            font=ctk.CTkFont(family="Arial", size=26, weight="bold"),
            anchor="center",
            justify="center",
            width=HILFE_TEXT_BREITE,
            wraplength=HILFE_TEXT_BREITE,
        )
        self._hilfe_ueberschrift.pack(anchor="center", pady=(2, 10))
        ctk.CTkLabel(
            kopf,
            text="Version 1.0",
            font=ctk.CTkFont(family="Arial", size=13),
            text_color="lightgray",
            anchor="center",
            justify="center",
        ).pack(anchor="center", pady=(0, 10))
        ctk.CTkFrame(self._mitte, height=1, fg_color="#2E2E36").pack(
            fill="x", pady=(2, 14)
        )

        schrift_titel = self._schrift_titel_klein
        abschnitte = (
            ("hilfe_s0_titel", "hilfe_s0_text", None),
            ("hilfe_s1_titel", "hilfe_s1_text", "help_main.png"),
            ("hilfe_s2_titel", "hilfe_s2_text", "help_options.png"),
            ("hilfe_s3_titel", "hilfe_s3_text", "help_table_player.png"),
            ("hilfe_s4_titel", "hilfe_s4_text", None),
            ("hilfe_s5_titel", "hilfe_s5_text", None),
            ("hilfe_s6_titel", "hilfe_s6_text", "help_zielordner.png"),
        )

        # Nummeriertes Inhaltsverzeichnis direkt unter der Titelseite.
        self._inhalt_ueberschrift = ctk.CTkLabel(
            self._mitte,
            text=t("hilfe_inhalt"),
            font=ctk.CTkFont(family="Arial", size=20, weight="bold"),
            anchor="w",
            justify="left",
            width=HILFE_TEXT_BREITE,
            wraplength=HILFE_TEXT_BREITE,
        )
        self._inhalt_ueberschrift.pack(pady=(0, 6))
        inhalt = ctk.CTkFrame(self._mitte, fg_color="transparent")
        inhalt.pack(fill="x", pady=(0, 8))
        for nummer, (titel_key, _text_key, _bild_name) in enumerate(
            abschnitte, 1
        ):
            label = ctk.CTkLabel(
                inhalt,
                text="%d. %s" % (nummer, t(titel_key)),
                font=ctk.CTkFont(family="Arial", size=16),
                text_color="#dfe3ea",
                anchor="w",
                justify="left",
                width=HILFE_TEXT_BREITE,
                wraplength=HILFE_TEXT_BREITE,
            )
            label.pack(fill="x", pady=1)
            label.configure(cursor="hand2")
            label.bind(
                "<Button-1>",
                lambda _ereignis, ziel=nummer: self._toc_springen(ziel),
            )
            label.bind(
                "<Enter>",
                lambda _ereignis, ziel=label: ziel.configure(
                    text_color="#ffffff"
                ),
            )
            label.bind(
                "<Leave>",
                lambda _ereignis, ziel=label: ziel.configure(
                    text_color="#dfe3ea"
                ),
            )
            self._toc_labels.append((label, titel_key, nummer))
        ctk.CTkFrame(self._mitte, height=1, fg_color="#2E2E36").pack(
            fill="x", pady=(10, 4)
        )

        for nummer, (titel_key, text_key, bild_name) in enumerate(abschnitte, 1):
            if nummer > 1:
                ctk.CTkFrame(
                    self._mitte, height=1, fg_color="#2E2E36"
                ).pack(fill="x", pady=(14, 10))
            titel = ctk.CTkLabel(
                self._mitte,
                text="%d. %s" % (nummer, t(titel_key)),
                font=schrift_titel,
                anchor="w",
                justify="left",
                width=HILFE_TEXT_BREITE,
                wraplength=HILFE_TEXT_BREITE,
            )
            titel.pack(pady=(0, 8))
            self._titel_labels.append((titel, titel_key, nummer))
            self._abschnitt_labels[nummer] = titel
            if bild_name:
                quelle = self._bild_quelle_laden(
                    ressourcen_pfad(HILFE_BILDER, bild_name)
                )
                if quelle is not None:
                    bild = self._bild_skaliert(quelle, HILFE_TEXT_BREITE)
                    label = ctk.CTkLabel(
                        self._mitte, text="", image=bild, anchor="center"
                    )
                    label.pack(side="top", pady=(2, 10))
                    self._bilder.append(bild)
                    self._bild_quellen.append((label, quelle))
            text = ctk.CTkLabel(
                self._mitte,
                text=t(text_key),
                font=self._schrift_text_klein,
                text_color="#dfe3ea",
                justify="left",
                anchor="w",
                width=HILFE_TEXT_BREITE,
                wraplength=HILFE_TEXT_BREITE,
            )
            text.pack(pady=(0, 22))
            self._text_labels.append((text, text_key))
            if nummer == 3:
                pdf_hinweis = ctk.CTkLabel(
                    self._mitte,
                    text=t("hilfe_pdf"),
                    font=self._schrift_text_klein,
                    text_color="#dfe3ea",
                    justify="left",
                    anchor="w",
                    width=HILFE_TEXT_BREITE,
                    wraplength=HILFE_TEXT_BREITE,
                )
                pdf_hinweis.pack(pady=(0, 22))
                self._text_labels.append((pdf_hinweis, "hilfe_pdf"))
            if nummer == 2:
                # Kurze Erklaerung der einstellbaren One-Shot/Loop-Grenze.
                grenze = ctk.CTkLabel(
                    self._mitte,
                    text=t("hilfe_grenze"),
                    font=self._schrift_text_klein,
                    text_color="#dfe3ea",
                    justify="left",
                    anchor="w",
                    width=HILFE_TEXT_BREITE,
                    wraplength=HILFE_TEXT_BREITE,
                )
                grenze.pack(pady=(0, 22))
                self._text_labels.append((grenze, "hilfe_grenze"))

        # Abschluss-Credits: feine Trennlinie und zentrierter Urheber-Hinweis.
        ctk.CTkFrame(self._mitte, height=1, fg_color="#2E2E36").pack(
            fill="x", pady=(18, 12)
        )
        self._credits_label = ctk.CTkLabel(
            self._mitte,
            text=t("hilfe_credits"),
            font=ctk.CTkFont(family="Arial", size=14),
            text_color="#9aa2b0",
            anchor="center",
            justify="center",
            width=HILFE_TEXT_BREITE,
            wraplength=HILFE_TEXT_BREITE,
        )
        self._credits_label.pack(anchor="center", pady=(0, 18))

        self._schliessen_knopf = ctk.CTkButton(
            self,
            text=t("hilfe_schliessen"),
            width=180,
            height=36,
            font=ctk.CTkFont(family="Arial", size=16, weight="bold"),
            command=self._schliessen,
        )
        self._schliessen_knopf.pack(pady=(2, 16))

        self.protocol("WM_DELETE_WINDOW", self._schliessen)
        self.bind("<Escape>", lambda _ereignis: self._schliessen())
        # Mausrad auch ueber Rand und Scrollbalken: der Scrollbereich selbst
        # scrollt bereits, ausserhalb uebernimmt dieser Zusatz.
        self.bind("<MouseWheel>", self._rad_ausserhalb, add="+")
        self.bind("<Configure>", self._fenster_breite_geaendert, add="+")

        # Alles im noch transparenten Fenster fertig layouten und skalieren.
        # Erst danach wird das Handbuch ueber Alpha sichtbar.
        self._breite_anwenden(self._fenster_breite_soll)
        self.update_idletasks()

        # Windows und CTk haben jetzt alle Elemente und den dunklen Rahmen
        # gezeichnet; erst dann die vollstaendige Deckkraft einblenden.
        self._anzeige_auftrag = self.after(120, self._alpha_anzeigen)

    def _alpha_anzeigen(self) -> None:
        """Blendet das fertig aufgebaute Handbuch einmalig voll sichtbar."""
        self._anzeige_auftrag = None
        try:
            if self.winfo_exists():
                self.attributes("-alpha", 1.0)
        except Exception:
            pass

    def _toc_springen(self, nummer: int) -> None:
        """Scrollt direkt zur Ueberschrift des gewaehlten Abschnitts."""
        ziel = self._abschnitt_labels.get(nummer)
        if ziel is None:
            return
        try:
            self.update_idletasks()
            y = max(0, ziel.winfo_rooty() - self._inhalt.winfo_rooty())
            gesamt = max(1, self._inhalt.winfo_height())
            anteil = max(0.0, min(1.0, y / float(gesamt)))
            self._inhalt._parent_canvas.yview_moveto(anteil)
        except Exception:
            pass

    def _platzieren(self) -> None:
        """Zentriert das Fenster ueber dem Hauptfenster."""
        try:
            faktor = self._master._bildschirmfaktor()
        except Exception:
            faktor = 1.0
        mb = int(self._master.winfo_width() / faktor)
        mh = int(self._master.winfo_height() / faktor)
        mx = int(self._master.winfo_rootx() / faktor)
        my = int(self._master.winfo_rooty() / faktor)
        breite = min(HILFE_BREITE, max(600, mb - 60))
        hoehe = min(HILFE_HOEHE, max(460, mh - 60))
        self._fenster_breite_soll = breite
        links = mx + max(0, (mb - breite) // 2)
        oben = my + max(0, (mh - hoehe) // 2)
        self.geometry(
            "%dx%d+%d+%d" % (breite, hoehe, max(0, links), max(0, oben))
        )

    def _titelbild_laden(
        self, pfad: Path, breite: int
    ) -> Optional[ctk.CTkImage]:
        """Laedt das Logo proportional fuer die Titel-Sektion."""
        if Image is None or not pfad.is_file():
            return None
        try:
            with Image.open(pfad) as datei:
                bild = datei.convert("RGB")
                quelle_breite, quelle_hoehe = bild.size
                if quelle_breite <= 0 or quelle_hoehe <= 0:
                    return None
                faktor = min(1.0, breite / float(quelle_breite))
                ziel = (
                    max(1, int(round(quelle_breite * faktor))),
                    max(1, int(round(quelle_hoehe * faktor))),
                )
                bild = bild.copy()
        except Exception:
            return None
        ctk_bild = ctk.CTkImage(light_image=bild, dark_image=bild, size=ziel)
        self._titel_bilder.append(ctk_bild)
        return ctk_bild

    def _rad_ausserhalb(self, ereignis: object) -> None:
        """Scrollt bei Mausrad-Ereignissen ausserhalb des Scrollbereichs."""
        widget = getattr(ereignis, "widget", None)
        while widget is not None:
            if widget is self._inhalt:
                return
            widget = getattr(widget, "master", None)
        try:
            delta = float(getattr(ereignis, "delta", 0) or 0)
        except Exception:
            return
        if not delta:
            return
        # Windows liefert 120 pro Raste, macOS nur 1 bis 3 - und beim
        # Trackpad auch Bruchteile, die int() sonst zu 0 machen wuerden.
        betrag = abs(delta)
        if betrag < 1.0:
            betrag = 1.0
        schritte = max(1, int(round(betrag / 6.0)))
        try:
            self._inhalt._parent_canvas.yview_scroll(
                -schritte if delta > 0 else schritte, "units"
            )
        except Exception:
            pass

    def _bild_quelle_laden(self, pfad: Path) -> Optional[object]:
        """Laedt einen Screenshot einmal als Original fuer spaetere Skalierung."""
        if Image is None or not pfad.is_file():
            return None
        try:
            with Image.open(pfad) as datei:
                bild = datei.convert("RGB")
                if bild.size[0] <= 0 or bild.size[1] <= 0:
                    return None
                return bild.copy()
        except Exception:
            return None

    def _bild_skaliert(self, quelle: object, breite: int) -> ctk.CTkImage:
        """Skaliert ein Originalbild scharf auf die gewuenschte Breite."""
        quelle_breite, quelle_hoehe = quelle.size
        faktor = max(0.01, breite / float(quelle_breite))
        ziel = (
            max(1, int(round(quelle_breite * faktor))),
            max(1, int(round(quelle_hoehe * faktor))),
        )
        if ziel != quelle.size:
            filter_ = (
                Image.Resampling.LANCZOS
                if hasattr(Image, "Resampling")
                else Image.LANCZOS
            )
            bild = quelle.resize(ziel, filter_)
        else:
            bild = quelle
        return ctk.CTkImage(light_image=bild, dark_image=bild, size=ziel)

    def _fenster_breite_geaendert(self, ereignis: object = None) -> None:
        """Entprellt Configure-Ereignisse und skaliert erst nach dem Resize."""
        if ereignis is not None and getattr(ereignis, "widget", None) is not self:
            return
        try:
            fenster_breite = int(getattr(ereignis, "width", 0) or 0)
        except Exception:
            fenster_breite = 0
        if fenster_breite <= 0:
            try:
                fenster_breite = int(self.winfo_width())
            except Exception:
                return
        if fenster_breite <= 1:
            return
        if (
            self._letzte_fensterbreite > 0
            and abs(fenster_breite - self._letzte_fensterbreite) <= 15
        ):
            return
        if self._breite_auftrag is not None:
            try:
                self.after_cancel(self._breite_auftrag)
            except Exception:
                pass
        self._breite_auftrag = self.after(150, self._breite_anwenden)

    def _breite_anwenden(self, fenster_breite: Optional[int] = None) -> None:
        """Passt Container, Bilder und Textumbruch an die Fensterbreite an."""
        if fenster_breite is not None and self._breite_auftrag is not None:
            try:
                self.after_cancel(self._breite_auftrag)
            except Exception:
                pass
        self._breite_auftrag = None
        if fenster_breite is None:
            try:
                fenster_breite = int(self.winfo_width())
            except Exception:
                return
            if fenster_breite <= 1:
                fenster_breite = self._fenster_breite_soll
        if (
            self._letzte_fensterbreite > 0
            and abs(fenster_breite - self._letzte_fensterbreite) <= 15
        ):
            return
        self._letzte_fensterbreite = fenster_breite
        breite = int(round(fenster_breite * 0.85))
        breite = max(320, min(1200, breite))
        gross = fenster_breite >= 1400
        if breite == self._mitte_breite and gross == self._schrift_gross:
            return
        self._mitte_breite = breite
        if gross != self._schrift_gross:
            self._schrift_gross = gross
            schrift_titel = (
                self._schrift_titel_gross
                if gross
                else self._schrift_titel_klein
            )
            schrift_text = (
                self._schrift_text_gross
                if gross
                else self._schrift_text_klein
            )
            for label, _key, _nummer in self._titel_labels:
                label.configure(font=schrift_titel)
            for label, _key in self._text_labels:
                label.configure(font=schrift_text)
        self._mitte.configure(width=breite)
        if self._hilfe_ueberschrift is not None:
            self._hilfe_ueberschrift.configure(
                width=breite, wraplength=breite
            )
        for label, _key, _nummer in self._titel_labels:
            label.configure(width=breite, wraplength=breite)
        for label, _key, _nummer in self._toc_labels:
            label.configure(width=breite, wraplength=breite)
        for label, _key in self._text_labels:
            label.configure(width=breite, wraplength=breite)
        if self._credits_label is not None:
            self._credits_label.configure(width=breite, wraplength=breite)
        for index, (label, quelle) in enumerate(self._bild_quellen):
            if quelle is None:
                continue
            neu = self._bild_skaliert(quelle, breite)
            label.configure(image=neu)
            if index < len(self._bilder):
                self._bilder[index] = neu

    def sprache_aktualisieren(self) -> None:
        """Schreibt das Handbuch in die aktuell gewaehlte Sprache um."""
        self.title(PROGRAMM_NAME + " - " + t("hilfe_titel"))
        if self._hilfe_ueberschrift is not None:
            self._hilfe_ueberschrift.configure(text=t("hilfe_titel"))
        self._inhalt_ueberschrift.configure(text=t("hilfe_inhalt"))
        for label, key, nummer in self._toc_labels:
            label.configure(text="%d. %s" % (nummer, t(key)))
        for label, key, nummer in self._titel_labels:
            label.configure(text="%d. %s" % (nummer, t(key)))
        for label, key in self._text_labels:
            label.configure(text=t(key))
        if self._credits_label is not None:
            self._credits_label.configure(text=t("hilfe_credits"))
        self._schliessen_knopf.configure(text=t("hilfe_schliessen"))

    def _schliessen(self) -> None:
        if self._anzeige_auftrag is not None:
            try:
                self.after_cancel(self._anzeige_auftrag)
            except Exception:
                pass
            self._anzeige_auftrag = None
        if self._breite_auftrag is not None:
            try:
                self.after_cancel(self._breite_auftrag)
            except Exception:
                pass
            self._breite_auftrag = None
        try:
            self._master._hilfe_fenster = None
        except Exception:
            pass
        self.destroy()


class ZielOrdnerDialog(ctk.CTkToplevel):

    """Freies Eingabefeld fuer einen eigenen Zielordner."""

    def __init__(
        self,
        master: object,
        basis: Path,
        aktuell: str,
        anzahl: int,
    ) -> None:
        super().__init__(master)
        self.ergebnis: Optional[str] = None
        self._basis = basis
        self._anzahl = anzahl
        self.title(t("ziel_aendern"))
        self.configure(fg_color="#131317")
        self.resizable(False, False)
        if hasattr(master, "_fenster_icon"):
            master._fenster_icon(self)  # type: ignore[attr-defined]
        self.transient(master)  # type: ignore[arg-type]
        self.grab_set()

        rahmen = ctk.CTkFrame(
            self, fg_color="#131317", corner_radius=12,
            border_width=1, border_color="#2E2E36",
        )
        rahmen.pack(fill="both", expand=True, padx=16, pady=16)
        rahmen.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            rahmen,
            text=t("ziel_frei"),
            font=ctk.CTkFont(family="Arial", size=14),
            anchor="w",
            justify="left",
        ).grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 4))

        self._auswahl = ctk.CTkEntry(
            rahmen,
            width=560,
            height=34,
            font=ctk.CTkFont(family="Arial", size=13),
            text_color="#111114",
            fg_color="#CFD3DA",
            border_color="#8A8F99",
        )
        self._auswahl.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 6))
        self._auswahl.insert(0, aktuell.strip())

        ctk.CTkLabel(
            rahmen,
            text=t("ziel_leer"),
            font=ctk.CTkFont(family="Arial", size=12),
            text_color="#98a2b3",
            anchor="w",
            justify="left",
            wraplength=560,
        ).grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 4))

        if anzahl > 1:
            ctk.CTkLabel(
                rahmen,
                text=t("ziel_mehrere", n=anzahl),
                font=ctk.CTkFont(family="Arial", size=12),
                text_color="#D4AF37",
                anchor="w",
                justify="left",
            ).grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 4))

        knoepfe = ctk.CTkFrame(rahmen, fg_color="transparent")
        knoepfe.grid(row=4, column=0, sticky="e", padx=12, pady=(8, 12))
        ctk.CTkButton(
            knoepfe,
            text=t("abbrechen"),
            width=110,
            height=32,
            font=ctk.CTkFont(family="Arial", size=13),
            **STIL_SILBER,
            command=self.destroy,
        ).grid(row=0, column=0, padx=(0, 8))
        ctk.CTkButton(
            knoepfe,
            text=t("ziel_uebernehmen"),
            width=130,
            height=32,
            font=ctk.CTkFont(family="Arial", size=13),
            **STIL_GOLD,
            command=self._uebernehmen,
        ).grid(row=0, column=1)

        self.update_idletasks()
        try:
            x = master.winfo_rootx() + 120  # type: ignore[attr-defined]
            y = master.winfo_rooty() + 120  # type: ignore[attr-defined]
            self.geometry("+%d+%d" % (max(0, x), max(0, y)))
        except Exception:
            pass
        self.after(60, self._auswahl.focus_set)

    def _uebernehmen(self) -> None:
        text = self._auswahl.get().strip().replace("\\", "/")
        teile = [teil.strip() for teil in text.split("/") if teil.strip()]
        if any(teil in (".", "..") for teil in teile) or ":" in text:
            messagebox.showwarning(PROGRAMM_NAME, t("ziel_ungueltig"))
            return
        if not teile:
            self.ergebnis = ""
            self.destroy()
            return
        bereinigt: List[str] = []
        for teil in teile:
            name = dateinamen_bereinigen(teil)
            if not name:
                messagebox.showwarning(PROGRAMM_NAME, t("ziel_ungueltig"))
                return
            bereinigt.append(name)
        relativ = "/".join(bereinigt)
        neu = self._basis.joinpath(*bereinigt)
        try:
            neu.mkdir(parents=True, exist_ok=True)
        except OSError as ausnahme:
            messagebox.showerror(
                PROGRAMM_NAME, t("ziel_fehler") + "\n" + str(ausnahme)
            )
            return
        self.ergebnis = relativ
        self.destroy()


class SampleOrganizer(ctk.CTk):
    """Hauptfenster der Anwendung."""

    def __init__(self) -> None:
        super().__init__()

        global LOOP_AB_SEKUNDEN
        # Beim Start immer die zuletzt gespeicherte Grenze uebernehmen.
        LOOP_AB_SEKUNDEN = loop_grenze_laden()

        self._quelle: Optional[Path] = None
        self._ziel: Optional[Path] = None
        self._eintraege: List[SortierEintrag] = []
        self._signatur: Optional[
            Tuple[str, str, bool, bool, bool, bool, int, int, str]
        ] = None
        self._laeuft = False
        self._sortiert_aktiv = False
        self._rest_modus = False
        self._vorschau_aktiv = False
        self._optionen_offen = False
        self._optionen_panel: Optional[ctk.CTkFrame] = None
        self._meldungen: "queue.Queue[dict]" = queue.Queue()
        self._zeilen_dateien: Dict[str, SortierEintrag] = {}
        self._audio = MiniPlayer()
        self._player_modus = "hinweis"
        self._player_auftrag: Optional[str] = None
        self._player_datei: Optional[Path] = None
        self._player_gestoppt = True
        self._player_text_var = tk.StringVar(value=t("player_hinweis"))
        self._player_zeit_var = tk.StringVar(value="0:00 / 0:00")
        self._dauer_breite = TABELLE_DAUER_BREITE
        self._spalten_minimum: Dict[str, int] = dict(TABELLE_MINDEST)
        self._spalten_ziel: Dict[str, int] = dict(TABELLE_MINDEST)
        self._spalten_sperre = False
        self._zug_trenner: Optional[int] = None
        self._zug_x = 0
        self._zug_breiten: Dict[str, int] = {}
        self._hilfe_fenster: Optional[HilfeFenster] = None

        self._quelle_var = tk.StringVar(value="")
        self._ziel_var = tk.StringVar(value="")
        self._modus_var = tk.StringVar(value="kopieren")
        self._sprache_var = tk.StringVar(value=SPRACHE)
        self._haupt_modus_var = tk.StringVar(
            value=haupt_modi()[haupt_modus_laden()]
        )
        self._eigene_var = tk.StringVar(value=konfig_laden())
        self._eigene_auftrag: Optional[str] = None
        self._zusatz_var = tk.StringVar(value=zusatz_endungen_laden())
        zusatz_endungen_setzen(self._zusatz_var.get())
        self._zusatz_auftrag: Optional[str] = None
        self._audio_var = tk.BooleanVar(value=True)
        self._grenze_var = tk.StringVar(value=loop_grenze_anzeige(LOOP_AB_SEKUNDEN))
        self._grenze_auftrag: Optional[str] = None
        self._preset_var = tk.BooleanVar(value=True)
        self._midi_var = tk.BooleanVar(value=True)
        self._note_var = tk.BooleanVar(value=False)
        self._note_modus_var = tk.StringVar(value=note_modi()[0])
        self._anzahl_var = tk.StringVar(value=t("anzahl_leer"))
        self._prozent_var = tk.StringVar(value=t("prozent", p=0))

        self.title(PROGRAMM_NAME + " v1.0")
        self.minsize(FENSTER_BREITE, FENSTER_HOEHE)
        self._startgroesse_setzen()
        self.configure(fg_color="#0B0B0D")
        self._fenster_icon()

        self._schrift_titel = ctk.CTkFont(family="Segoe UI", size=24, weight="bold")
        self._schrift_abschnitt = ctk.CTkFont(family="Segoe UI", size=14, weight="bold")
        self._schrift_text = ctk.CTkFont(family="Segoe UI", size=12)
        self._schrift_knopf = ctk.CTkFont(family="Segoe UI", size=13, weight="bold")

        self._aufbau()
        self._audio.lautstaerke_setzen(0.8)
        self.protocol("WM_DELETE_WINDOW", self._beenden)

    def _bildschirmfaktor(self) -> float:
        """Skalierung der Oberflaeche (z. B. 1,25 bei 125 %)."""
        try:
            return max(0.5, float(ctk.ScalingTracker.get_window_scaling(self)))
        except Exception:
            return 1.0

    def _startgroesse_setzen(self) -> None:
        """Oeffnet in der Mindestgroesse, zentriert und oberhalb der Taskleiste."""
        faktor = self._bildschirmfaktor()
        x, y, breite, hoehe = _arbeitsflaeche(
            self.winfo_screenwidth(), self.winfo_screenheight()
        )
        # In Fenster-Einheiten umrechnen (customtkinter skaliert geometry).
        verfuegbar_b = max(320, int(breite / faktor))
        verfuegbar_h = max(240, int((hoehe - FENSTER_RAND_HOEHE) / faktor))
        fenster_b = min(FENSTER_BREITE, verfuegbar_b)
        fenster_h = min(FENSTER_HOEHE, verfuegbar_h)
        if (fenster_b, fenster_h) != (FENSTER_BREITE, FENSTER_HOEHE):
            # Sehr kleine Bildschirme: auch die Mindestgroesse mitwachsen
            # lassen, damit unten nichts abgeschnitten wird.
            self.minsize(fenster_b, fenster_h)
        links = int(x / faktor) + max(0, (verfuegbar_b - fenster_b) // 2)
        oben = int(y / faktor) + max(
            0, (verfuegbar_h - fenster_h) // 2 - FENSTER_UEBER_MITTE
        )
        self.geometry(
            "%dx%d+%d+%d" % (fenster_b, fenster_h, max(0, links), max(0, oben))
        )

    # -- Aufbau ------------------------------------------------------------

    def _aufbau(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        self._kopfbereich()
        self._ordnerbereich()
        self._aktionsbereich()
        self._tabellenbereich()
        self._playerbereich()
        # Das Options-Panel wird zuletzt erzeugt, damit es als Overlay
        # ueber Tabelle und Player-Leiste liegt.
        self._optionenbereich()

    def _lade_logo(self) -> Optional[ctk.CTkImage]:
        """Laedt das Logo proportional skaliert fuer den Kopfbereich."""
        if Image is None:
            return None
        pfad = ressourcen_pfad(LOGO_DATEI)
        if not pfad.is_file():
            return None
        try:
            with Image.open(pfad) as datei:
                breite, hoehe = datei.size
                if breite <= 0 or hoehe <= 0:
                    return None
                faktor = min(
                    LOGO_MAX_BREITE / float(breite),
                    LOGO_MAX_HOEHE / float(hoehe),
                    1.0,
                )
                ziel = (
                    max(1, int(round(breite * faktor))),
                    max(1, int(round(hoehe * faktor))),
                )
                self._logo_bild = datei.convert("RGBA").copy()
        except Exception:
            return None
        return ctk.CTkImage(
            light_image=self._logo_bild, dark_image=self._logo_bild, size=ziel
        )

    def _fenster_icon(self, ziel: Optional[tk.Misc] = None) -> None:
        """Setzt das Logo als Fenster-Icon fuer Titelleiste und Taskleiste."""
        fenster = self if ziel is None else ziel
        if sys.platform == "win32":
            try:
                import ctypes

                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                    "SampleOrganizer.App"
                )
            except Exception:
                pass

        pfad = ressourcen_pfad(ICON_DATEI)
        if not pfad.is_file():
            return

        self._icon_bild = self._icon_photo(pfad)
        if self._icon_bild is not None:
            try:
                fenster.iconphoto(True, self._icon_bild)
            except Exception:
                self._icon_bild = None

        if sys.platform != "win32":
            return

        # CustomTkinter setzt 200 ms nach dem Start sein eigenes Icon, solange
        # iconbitmap() nicht aufgerufen wurde. Das fertige .ico verhindert das.
        ico = ressourcen_pfad("app_icon.ico")
        if not ico.is_file():
            ico = self._ico_erzeugen(pfad)
        if ico is not None:
            try:
                fenster.iconbitmap(str(ico))
            except Exception:
                pass

    def _icon_photo(self, pfad: Path) -> Optional[object]:
        """Laedt das Logo als Tk-Bild fuer iconphoto()."""
        try:
            if Image is not None and ImageTk is not None:
                with Image.open(pfad) as datei:
                    bild = datei.convert("RGBA")
                bild.thumbnail((ICON_GROESSE, ICON_GROESSE))
                return ImageTk.PhotoImage(bild)
            return tk.PhotoImage(file=str(pfad))
        except Exception:
            return None

    def _ico_erzeugen(self, pfad: Path) -> Optional[Path]:
        """Wandelt das Logo in ein Windows-Icon mit mehreren Groessen."""
        if Image is None:
            return None
        ziel = Path(tempfile.gettempdir()) / "sample_organizer_icon.ico"
        try:
            with Image.open(pfad) as datei:
                bild = datei.convert("RGBA")
            bild.save(
                ziel,
                format="ICO",
                sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)],
            )
        except Exception:
            return None
        return ziel

    def _kopfbereich(self) -> None:
        rahmen = ctk.CTkFrame(self, fg_color="transparent")
        # Oben und unten derselbe Abstand: Der Ordnerbereich beginnt direkt
        # unter dieser Kopfzeile; das Logo sitzt exakt zwischen Fensterrand
        # und Ordnerbereich.
        rahmen.grid(row=0, column=0, sticky="ew", padx=20, pady=(12, 12))
        # Drei Spalten: Logo links, freie Mitte, die Bedienknoepfe rechts.
        # Nur die Mitte waechst mit.
        rahmen.grid_columnconfigure(0, weight=0)
        rahmen.grid_columnconfigure(1, weight=1)
        rahmen.grid_columnconfigure(2, weight=0)
        self._logo = self._lade_logo()
        if self._logo is not None:
            # nsw: Das Label fuellt die Hoehe der Kopfzeile; anchor="w"
            # zentriert das Logo darin auf der Hoehe des R-Buttons.
            self._logo_label = ctk.CTkLabel(
                rahmen, text="", image=self._logo, anchor="w"
            )
            self._logo_label.grid(row=0, column=0, sticky="nsw")
        else:
            self._logo_label = ctk.CTkLabel(
                rahmen, text=PROGRAMM_NAME, font=self._schrift_titel, anchor="w"
            )
            self._logo_label.grid(row=0, column=0, sticky="nsw")

        # Rechte Kopfzeile: Reset und Hilfe nebeneinander ganz oben,
        # darunter Sprache und Optionen. Die unteren Knoepfe behalten
        # ihre Position, weil die Spalte rechtsbuendig bleibt.
        rechts = ctk.CTkFrame(rahmen, fg_color="transparent")
        rechts.grid(row=0, column=2, sticky="e")

        kopf_rechts = ctk.CTkFrame(rechts, fg_color="transparent")
        kopf_rechts.pack(anchor="e", pady=(0, 6))

        # Quadratischer Reset-Knopf im selben Design wie die uebrigen Knoepfe.
        self._knopf_reset = ctk.CTkButton(
            kopf_rechts,
            text="R",
            width=32,
            height=32,
            font=self._schrift_knopf,
            **STIL_SILBER,
        )
        self._knopf_reset.pack(side="left", padx=(0, 6))
        # Weiterhin erst per Doppelklick zuruecksetzen, damit ein einzelner
        # Klick nicht versehentlich die Vorschau verwirft.
        self._knopf_reset.bind("<Double-Button-1>", self._reset_doppelklick)
        self._knopf_reset._canvas.bind(
            "<Double-Button-1>", self._reset_doppelklick
        )

        self._knopf_hilfe = ctk.CTkButton(
            kopf_rechts,
            text="? " + t("hilfe"),
            width=140,
            height=32,
            font=self._schrift_knopf,
            **STIL_SILBER,
            command=self._hilfe_oeffnen,
        )
        self._knopf_hilfe.pack(side="left")
        # Schon beim Druecken oeffnen: kein zweiter Klick noetig, auch wenn
        # ein globales Klick-Event oder der Fokuswechsel dazwischenkommt.
        self._knopf_hilfe._canvas.bind(
            "<Button-1>", self._hilfe_klick, add="+"
        )

        self._sprache_auswahl = ctk.CTkOptionMenu(
            rechts,
            variable=self._sprache_var,
            values=list(SPRACHEN) or [SPRACHE],
            width=140,
            height=32,
            font=self._schrift_knopf,
            fg_color="#CFD3DA",
            button_color="#B9BEC7",
            button_hover_color="#E3E6EC",
            text_color="#111114",
            dropdown_fg_color="#131317",
            dropdown_hover_color="#2B2B33",
            dropdown_text_color="#E7E9EE",
            dropdown_font=self._schrift_text,
            anchor="w",
            command=self._sprache_wechseln,
        )
        self._sprache_auswahl.pack(anchor="e", pady=(0, 6))

        self._knopf_optionen = ctk.CTkButton(
            rechts,
            text=t("optionen_zu"),
            width=140,
            height=32,
            font=self._schrift_knopf,
            **STIL_SILBER,
            command=self._optionen_umschalten,
        )
        self._knopf_optionen.pack(anchor="e")

    def _ordnerbereich(self) -> None:
        rahmen = ctk.CTkFrame(
            self, corner_radius=12, fg_color="#131317", border_width=1, border_color="#2E2E36"
        )
        # Kein oberer Zusatzabstand: Die 12 px der Kopfzeile gelten oben
        # und unten gleich; unten folgt der Abstand zum Aktionsbereich.
        rahmen.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 8))
        rahmen.grid_columnconfigure(1, weight=1)

        self._label_ordner = ctk.CTkLabel(
            rahmen, text=t("ordner"), font=self._schrift_abschnitt, anchor="w"
        )
        self._label_ordner.grid(
            row=0, column=0, columnspan=3, sticky="w", padx=16, pady=(12, 2)
        )

        self._label_quelle = ctk.CTkLabel(
            rahmen, text=t("quelle"), font=self._schrift_text, anchor="w"
        )
        self._label_quelle.grid(
            row=1, column=0, sticky="w", padx=(16, 10), pady=4
        )
        self._quelle_eingabe = ctk.CTkEntry(
            rahmen,
            textvariable=self._quelle_var,
            state="disabled",
            placeholder_text=t("quelle_platzhalter"),
            height=34,
        )
        self._quelle_eingabe.grid(row=1, column=1, sticky="ew", pady=4)
        self._knopf_quelle = ctk.CTkButton(
            rahmen,
            text=t("quelle_waehlen"),
            width=190,
            height=34,
            font=self._schrift_knopf,
            **STIL_SILBER,
            command=self._quelle_waehlen,
        )
        self._knopf_quelle.grid(row=1, column=2, sticky="e", padx=(10, 16), pady=4)

        self._label_ziel = ctk.CTkLabel(
            rahmen, text=t("ziel"), font=self._schrift_text, anchor="w"
        )
        self._label_ziel.grid(
            row=2, column=0, sticky="w", padx=(16, 10), pady=4
        )
        self._ziel_eingabe = ctk.CTkEntry(
            rahmen,
            textvariable=self._ziel_var,
            state="disabled",
            placeholder_text=t("ziel_platzhalter"),
            height=34,
        )
        self._ziel_eingabe.grid(row=2, column=1, sticky="ew", pady=4)
        self._knopf_ziel = ctk.CTkButton(
            rahmen,
            text=t("ziel_waehlen"),
            width=190,
            height=34,
            font=self._schrift_knopf,
            **STIL_SILBER,
            command=self._ziel_waehlen,
        )
        self._knopf_ziel.grid(row=2, column=2, sticky="e", padx=(10, 16), pady=4)

        self._label_anzahl = ctk.CTkLabel(
            rahmen,
            textvariable=self._anzahl_var,
            font=self._schrift_text,
            text_color="#7f8a9a",
            anchor="w",
        )
        self._label_anzahl.grid(
            row=3, column=0, columnspan=3, sticky="w", padx=16, pady=(2, 12)
        )
        self._aktionen_faerben()

    def _optionenbereich(self) -> None:
        """Baut das schwebende Options-Panel; sichtbar wird es erst per Klick."""
        rahmen = ctk.CTkFrame(
            self,
            corner_radius=12,
            fg_color="#0B0B0D",
            border_width=1,
            border_color="#2E2E36",
        )
        rahmen.grid_columnconfigure(0, weight=1)
        self._optionen_panel = rahmen

        self._label_optionen = ctk.CTkLabel(
            rahmen, text=t("optionen"), font=self._schrift_abschnitt, anchor="w"
        )
        self._label_optionen.grid(
            row=0, column=0, sticky="w", padx=16, pady=(12, 6)
        )

        self._radio_kopieren = ctk.CTkRadioButton(
            rahmen,
            text=t("kopieren"),
            variable=self._modus_var,
            value="kopieren",
            font=self._schrift_text,
            **STIL_OPTION_KREIS,
        )
        self._radio_kopieren.grid(row=1, column=0, sticky="w", padx=16, pady=2)

        self._radio_verschieben = ctk.CTkRadioButton(
            rahmen,
            text=t("verschieben"),
            variable=self._modus_var,
            value="verschieben",
            font=self._schrift_text,
            **STIL_OPTION_KREIS,
        )
        self._radio_verschieben.grid(row=2, column=0, sticky="w", padx=16, pady=2)

        self._audio_kasten = ctk.CTkCheckBox(
            rahmen,
            text=t("audio_sortieren"),
            variable=self._audio_var,
            onvalue=True,
            offvalue=False,
            font=self._schrift_text,
            **STIL_OPTION_KASTEN,
            command=self._filter_umschalten,
        )
        self._audio_kasten.grid(row=3, column=0, sticky="w", padx=16, pady=(8, 2))

        # One-Shot/Loop-Grenze: direkt unter der Audio-Checkbox.
        self._grenze_rahmen = ctk.CTkFrame(rahmen, fg_color="transparent")
        self._label_grenze = ctk.CTkLabel(
            self._grenze_rahmen,
            text=t("loop_grenze"),
            font=self._schrift_text,
            text_color="#98a2b3",
            anchor="w",
        )
        self._label_grenze.grid(row=0, column=0, sticky="w")
        self._grenze_eingabe = ctk.CTkEntry(
            self._grenze_rahmen,
            textvariable=self._grenze_var,
            height=30,
            width=70,
        )
        self._grenze_eingabe.grid(row=0, column=1, sticky="w", padx=(10, 0))
        self._grenze_eingabe.bind(
            "<KeyRelease>", self._grenze_eingabe_geaendert, add="+"
        )
        self._grenze_eingabe.bind(
            "<FocusOut>", self._grenze_eingabe_geaendert, add="+"
        )
        self._grenze_rahmen.grid(
            row=4, column=0, sticky="w", padx=16, pady=(2, 2)
        )
        # Das Feld haengt direkt am Zustand der Audio-Checkbox.
        self._grenze_umschalten()

        self._preset_kasten = ctk.CTkCheckBox(
            rahmen,
            text=t("presets_sortieren"),
            variable=self._preset_var,
            onvalue=True,
            offvalue=False,
            font=self._schrift_text,
            **STIL_OPTION_KASTEN,
            command=self._filter_umschalten,
        )
        self._preset_kasten.grid(row=5, column=0, sticky="w", padx=16, pady=(2, 2))

        # Zusaetzliche Preset-Endungen: direkt unter der Preset-Checkbox.
        self._zusatz_rahmen = ctk.CTkFrame(rahmen, fg_color="transparent")
        self._label_zusatz = ctk.CTkLabel(
            self._zusatz_rahmen,
            text=t("zusatz"),
            font=self._schrift_text,
            text_color="#98a2b3",
            anchor="w",
        )
        self._label_zusatz.grid(row=0, column=0, sticky="w")
        self._zusatz_eingabe = ctk.CTkEntry(
            self._zusatz_rahmen,
            textvariable=self._zusatz_var,
            placeholder_text=".ksd, .alp, .bwpreset",
            height=30,
            width=300,
        )
        self._zusatz_eingabe.grid(row=0, column=1, sticky="w", padx=(12, 0))
        # Das Feld haengt direkt am Zustand der Preset-Checkbox.
        self._zusatz_umschalten()
        self._zusatz_eingabe.bind(
            "<KeyRelease>", self._zusatz_eingabe_geaendert, add="+"
        )
        self._zusatz_eingabe.bind(
            "<FocusOut>", self._zusatz_eingabe_geaendert, add="+"
        )
        self._zusatz_rahmen.grid(
            row=6, column=0, sticky="w", padx=16, pady=(2, 2)
        )

        self._midi_kasten = ctk.CTkCheckBox(
            rahmen,
            text=t("midi_sortieren"),
            variable=self._midi_var,
            onvalue=True,
            offvalue=False,
            font=self._schrift_text,
            **STIL_OPTION_KASTEN,
            command=self._filter_umschalten,
        )
        self._midi_kasten.grid(row=7, column=0, sticky="w", padx=16, pady=(2, 2))

        ctk.CTkLabel(
            rahmen,
            text=t("haupt"),
            font=self._schrift_text,
            text_color="#98a2b3",
            anchor="w",
        ).grid(row=9, column=0, sticky="w", padx=16, pady=(8, 0))

        self._hauptordner_auswahl = ctk.CTkOptionMenu(
            rahmen,
            variable=self._haupt_modus_var,
            values=haupt_modi(),
            font=self._schrift_knopf,
            width=600,
            height=30,
            command=lambda _wert: self._hauptordner_umschalten(),
            **STIL_OPTION_AUSWAHL,
        )
        self._hauptordner_auswahl.grid(
            row=10, column=0, sticky="w", padx=16, pady=(2, 2)
        )

        self._eigene_rahmen = ctk.CTkFrame(rahmen, fg_color="transparent")
        self._label_eigene = ctk.CTkLabel(
            self._eigene_rahmen,
            text=t("eigene"),
            font=self._schrift_text,
            text_color="#98a2b3",
            anchor="w",
        )
        self._label_eigene.grid(row=0, column=0, sticky="w")
        self._eigene_eingabe = ctk.CTkEntry(
            self._eigene_rahmen,
            textvariable=self._eigene_var,
            height=30,
            width=500,
        )
        self._eigene_eingabe.grid(row=1, column=0, sticky="w", pady=(4, 0))
        self._eigene_eingabe.bind(
            "<KeyRelease>", self._eigene_eingabe_geaendert, add="+"
        )
        self._eigene_eingabe.bind(
            "<FocusOut>", self._eigene_eingabe_geaendert, add="+"
        )
        self._eigene_rahmen.grid(
            row=11, column=0, sticky="w", padx=16, pady=(4, 0)
        )
        # Die eigene Zeile erscheint nur bei Modus 3.
        self._eigene_rahmen.grid_remove()

        self._note_kasten = ctk.CTkCheckBox(
            rahmen,
            text=t("note"),
            variable=self._note_var,
            onvalue=True,
            offvalue=False,
            font=self._schrift_text,
            **STIL_OPTION_KASTEN,
            command=self._note_umschalten,
        )
        self._note_kasten.grid(row=12, column=0, sticky="w", padx=16, pady=(8, 2))

        self._note_auswahl = ctk.CTkOptionMenu(
            rahmen,
            variable=self._note_modus_var,
            values=note_modi(),
            font=self._schrift_knopf,
            width=520,
            height=30,
            state="disabled",
            **STIL_OPTION_AUSWAHL,
            command=lambda _wert: self._filter_umschalten(),
        )
        self._note_auswahl.grid(row=13, column=0, sticky="w", padx=16, pady=(2, 2))

        self._label_hinweis = ctk.CTkLabel(
            rahmen,
            text=t("hinweis"),
            font=self._schrift_text,
            text_color="#7f8a9a",
            anchor="w",
            wraplength=560,
            justify="left",
        )
        self._label_hinweis.grid(
            row=14, column=0, sticky="w", padx=16, pady=(4, 12)
        )

        # Klick ausserhalb des Panels schliesst es wieder.
        self.bind("<Button-1>", self._optionen_klick, add="+")

    def _aktionsbereich(self) -> None:
        rahmen = ctk.CTkFrame(
            self, corner_radius=12, fg_color="#131317", border_width=1, border_color="#2E2E36"
        )
        rahmen.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 8))
        rahmen.grid_columnconfigure(2, weight=1)

        self._knopf_vorschau = ctk.CTkButton(
            rahmen,
            text=t("vorschau"),
            width=210,
            height=40,
            font=self._schrift_knopf,
            **STIL_SILBER,
            command=self._vorschau_starten,
        )
        self._knopf_vorschau.grid(row=0, column=0, sticky="w", padx=(16, 10), pady=(14, 6))

        self._knopf_sortieren = ctk.CTkButton(
            rahmen,
            text=t("sortieren"),
            width=210,
            height=40,
            font=self._schrift_knopf,
            **STIL_SILBER,
            text_color_disabled="#111114",
            command=self._sortieren_starten,
        )
        self._knopf_sortieren.grid(row=0, column=1, sticky="w", padx=(0, 12), pady=(14, 6))

        self._fortschritt = ctk.CTkProgressBar(
            rahmen,
            height=14,
            corner_radius=7,
            progress_color="#CFD3DA",
            fg_color="#1E1E24",
            border_width=1,
            border_color="#CFD3DA",
        )
        self._fortschritt.grid(row=0, column=2, sticky="ew", padx=(0, 10), pady=(14, 6))
        self._fortschritt.set(0.0)

        ctk.CTkLabel(
            rahmen,
            textvariable=self._prozent_var,
            font=self._schrift_text,
            width=58,
            anchor="e",
        ).grid(row=0, column=3, sticky="e", padx=(0, 16), pady=(14, 6))


    def _tabellenbereich(self) -> None:
        rahmen = ctk.CTkFrame(
            self, corner_radius=12, fg_color="#131317", border_width=1, border_color="#2E2E36"
        )
        self._tabelle_rahmen = rahmen
        rahmen.grid(row=3, column=0, sticky="nsew", padx=20, pady=(0, 8))
        rahmen.grid_rowconfigure(1, weight=1)
        rahmen.grid_columnconfigure(0, weight=1)

        # PDF-Export sitzt kompakt oberhalb der Vorschau-Tabelle.
        self._knopf_pdf = ctk.CTkButton(
            rahmen,
            text=t("pdf_button"),
            width=170,
            height=28,
            font=self._schrift_knopf,
            **STIL_SILBER,
            text_color_disabled="#4A4D55",
            state="disabled",
            command=self._vorschau_pdf_speichern,
        )
        self._knopf_pdf.grid(
            row=0, column=0, columnspan=2, sticky="e", padx=(12, 10), pady=(10, 0)
        )

        stil = ttk.Style(self)
        try:
            stil.theme_use("clam")
        except tk.TclError:
            pass
        stil.configure(
            "Samples.Treeview",
            background="#0F0F13",
            fieldbackground="#0F0F13",
            foreground="#E6E8EC",
            rowheight=26,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        stil.configure(
            "Samples.Treeview.Heading",
            background="#1A1A20",
            foreground="#E9EBEF",
            lightcolor="#3A3A44",
            darkcolor="#1A1A20",
            bordercolor="#2E2E36",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
        )
        stil.map(
            "Samples.Treeview",
            background=[("selected", "#3A3016")],
            foreground=[("selected", "#F5DC82")],
        )
        stil.map("Samples.Treeview.Heading", background=[("active", "#24242B")])

        self._tabelle = ttk.Treeview(
            rahmen,
            columns=(
                "behalten",
                "dateiname",
                "zielordner",
                "genre",
                "dauer",
            ),
            show="headings",
            style="Samples.Treeview",
            selectmode="browse",
        )
        self._tabelle.heading("behalten", text="☐", anchor="center")
        self._tabelle.heading("dateiname", text=t("spalte_name"), anchor="w")
        self._tabelle.heading("zielordner", text=t("spalte_ziel"), anchor="w")
        self._tabelle.heading("genre", text=t("spalte_genre"), anchor="w")
        self._tabelle.heading("dauer", text=t("spalte_dauer"), anchor="e")
        self._schrift_tabelle_kopf = tkfont.Font(
            root=self, font=stil.lookup("Samples.Treeview.Heading", "font")
        )
        # Startbreiten direkt aus den Ueberschriften der Sprache messen;
        # die Feinverteilung uebernimmt spaeter _tabellenbreiten_setzen().
        (
            self._dauer_breite,
            self._spalten_minimum,
            self._spalten_ziel,
        ) = self._spaltenmasse()
        for spalte, _schluessel in TABELLE_SPALTEN[:-1]:
            if spalte == "behalten":
                self._tabelle.column(
                    spalte,
                    width=TABELLE_BEHALTEN_BREITE,
                    minwidth=TABELLE_BEHALTEN_BREITE,
                    anchor="center",
                    stretch=False,
                )
                continue
            self._tabelle.column(
                spalte,
                width=max(
                    TABELLE_START[spalte], self._spalten_minimum[spalte]
                ),
                minwidth=self._spalten_minimum[spalte],
                anchor="w",
                stretch=True,
            )
        # Ganz rechts: feste Breite und kein Stretch, damit die Spalte
        # "Samplelaenge" nie nach rechts aus dem Rahmen rutscht.
        self._tabelle.column(
            "dauer",
            width=self._dauer_breite,
            minwidth=self._dauer_breite,
            anchor="e",
            stretch=False,
        )
        self._tabelle.tag_configure("gerade", background="#0F0F13")
        self._tabelle.tag_configure("ungerade", background="#0C0C0F")
        self._tabelle.grid(row=1, column=0, sticky="nsew", padx=(12, 0), pady=(6, 12))

        rollbalken = ctk.CTkScrollbar(rahmen, orientation="vertical", command=self._tabelle.yview)
        rollbalken.grid(row=1, column=1, sticky="ns", padx=(4, 10), pady=(6, 12))
        self._tabelle.configure(yscrollcommand=rollbalken.set)
        # Einfacher Klick markiert nur; erst Doppelklick startet die Vorhoer-Wiedergabe.
        self._tabelle.bind("<<TreeviewSelect>>", self._tabellen_klick, add="+")
        self._tabelle.bind("<Double-1>", self._tabellen_doppelklick, add="+")
        self._tabelle.bind("<space>", self._leertaste, add="+")
        # Fensterbreite und manuelles Ziehen halten die Spalten passend.
        self._tabelle.bind("<Configure>", self._tabellen_groesse, add="+")
        self._tabelle.bind("<Button-1>", self._tabellen_trenner_sperre, add="+")
        self._tabelle.bind("<Button-1>", self._tabellen_auswahl_klick, add="+")
        self._tabelle.bind("<B1-Motion>", self._tabellen_trenner_zug, add="+")
        self._tabelle.bind("<Motion>", self._tabellen_trenner_cursor, add="+")
        self._tabelle.bind("<ButtonRelease-1>", self._tabellen_trenner, add="+")
        # Wunschbreiten aus den Ueberschriften sofort hinterlegen, damit
        # bereits das erste Layout die Ueberschriften voll zeigt.
        self._spalten_neu_planen()

    def _playerbereich(self) -> None:
        """Schmale Mini-Player-Leiste direkt unter der Vorschau-Tabelle."""
        rahmen = ctk.CTkFrame(
            self, corner_radius=12, fg_color="#131317", border_width=1, border_color="#2E2E36"
        )
        rahmen.grid(row=4, column=0, sticky="ew", padx=20, pady=(0, 8))
        rahmen.grid_columnconfigure(1, weight=1)
        self._player_rahmen = rahmen

        self._knopf_player = ctk.CTkButton(
            rahmen,
            text="▶",
            width=36,
            height=28,
            font=self._schrift_knopf,
            **STIL_SILBER,
            command=self._leertaste,
        )
        self._knopf_player.grid(row=0, column=0, padx=(10, 8), pady=6)
        self._knopf_player.bind("<space>", self._leertaste, add="+")

        self._label_player = ctk.CTkLabel(
            rahmen,
            textvariable=self._player_text_var,
            font=self._schrift_text,
            text_color="#98a2b3",
            anchor="w",
        )
        self._label_player.grid(row=0, column=1, sticky="ew", pady=6)
        self._label_player.bind("<space>", self._leertaste, add="+")

        self._player_fortschritt = ctk.CTkProgressBar(
            rahmen,
            width=150,
            height=8,
            corner_radius=4,
            progress_color="#CFD3DA",
            fg_color="#1E1E24",
        )
        self._player_fortschritt.grid(row=0, column=2, padx=(10, 8))
        self._player_fortschritt.set(0.0)

        ctk.CTkLabel(
            rahmen,
            textvariable=self._player_zeit_var,
            font=self._schrift_text,
            text_color="#98a2b3",
            width=82,
            anchor="e",
        ).grid(row=0, column=3, sticky="e")

        self._player_lautstaerke = ctk.CTkSlider(
            rahmen,
            from_=0,
            to=100,
            width=100,
            height=14,
            button_color="#CFD3DA",
            button_hover_color="#E3E6EC",
            progress_color="#CFD3DA",
            fg_color="#1E1E24",
            command=self._lautstaerke_geaendert,
        )
        self._player_lautstaerke.set(80)
        self._player_lautstaerke.grid(row=0, column=4, padx=(8, 12))

    # -- Aktionen der Oberflaeche ------------------------------------------

    def _quelle_waehlen(self) -> None:
        ordner = filedialog.askdirectory(title=t("quelle_waehlen"))
        if not ordner:
            return
        self._quelle = Path(ordner)
        self._quelle_var.set(ordner)
        self._sortiert_aktiv = False
        self._sortierknopf_faerben(False)
        self._aktionen_faerben()
        self._vorschau_verwerfen()
        self._dateianzahl_zeigen()

    def _ziel_waehlen(self) -> None:
        ordner = filedialog.askdirectory(title=t("ziel_waehlen"))
        if not ordner:
            return
        self._ziel = Path(ordner)
        self._ziel_var.set(ordner)
        self._sortiert_aktiv = False
        self._sortierknopf_faerben(False)
        self._aktionen_faerben()
        self._vorschau_verwerfen()
        self._dateianzahl_zeigen()

    def _vorschauknopf_faerben(self, gold: bool) -> None:
        """Faerbt nur den Vorschau-Button (Silber oder Gold)."""
        knopf = getattr(self, "_knopf_vorschau", None)
        if knopf is not None:
            knopf.configure(**(STIL_GOLD if gold else STIL_SILBER))

    def _sortierknopf_faerben(self, gold: bool) -> None:
        """Faerbt nur den Sortieren-Button (Silber oder Gold)."""
        knopf = getattr(self, "_knopf_sortieren", None)
        if knopf is not None:
            knopf.configure(**(STIL_GOLD if gold else STIL_SILBER))

    def _sortierknopf_beschriften(self) -> None:
        """Zeigt im Rest-Modus "Rest sortieren" statt "Jetzt sortieren"."""
        knopf = getattr(self, "_knopf_sortieren", None)
        if knopf is None:
            return
        rest = bool(self._rest_modus and self._eintraege)
        knopf.configure(text=t("rest_sortieren") if rest else t("sortieren"))

    def _resetknopf_faerben(self) -> None:
        """Reset-Knopf: Silber ohne Quellordner, Gold sobald einer gewaehlt ist."""
        knopf = getattr(self, "_knopf_reset", None)
        if knopf is None:
            return
        knopf.configure(**(STIL_GOLD if self._quelle is not None else STIL_SILBER))

    def _aktionen_faerben(self) -> None:
        """Silber = wartet, Gold = bereit/aktiv; zentral fuer alle Knoepfe."""
        quelle = self._quelle is not None
        ziel = self._ziel is not None
        tabelle = getattr(self, "_tabelle", None)
        auswahl = bool(tabelle.selection()) if tabelle is not None else False
        gewaehlt = auswahl and not self._player_gestoppt
        spielt = self._audio.laeuft
        zustaende = (
            ("_knopf_quelle", quelle),
            ("_knopf_ziel", ziel),
            ("_knopf_player", spielt or gewaehlt),
        )
        for name, bereit in zustaende:
            knopf = getattr(self, name, None)
            if knopf is not None:
                knopf.configure(**(STIL_GOLD if bereit else STIL_SILBER))
        farben = STIL_GOLD if (spielt or gewaehlt) else STIL_SILBER
        hauptleiste = getattr(self, "_fortschritt", None)
        if hauptleiste is not None:
            sortierfarben = STIL_GOLD if self._sortiert_aktiv else STIL_SILBER
            hauptleiste.configure(
                progress_color=sortierfarben["fg_color"],
                border_color=sortierfarben["border_color"],
            )
        leiste = getattr(self, "_player_fortschritt", None)
        if leiste is not None:
            leiste.configure(
                progress_color=farben["fg_color"],
                fg_color="#1E1E24",
            )
        regler = getattr(self, "_player_lautstaerke", None)
        if regler is not None:
            regler.configure(
                progress_color=farben["fg_color"],
                button_color=farben["fg_color"],
                button_hover_color=farben["hover_color"],
                fg_color="#1E1E24",
            )
        self._resetknopf_faerben()

    def _vorschau_verwerfen(self) -> None:
        self._rest_modus = False
        self._vorschau_aktiv = False
        self._vorschauknopf_faerben(False)
        self._wiedergabe_zuruecksetzen()
        self._eintraege = []
        self._signatur = None
        self._tabelle_leeren()
        self._fortschritt.set(0.0)
        self._prozent_var.set(t("prozent", p=0))
        self._pdf_knopf_aktualisieren()
        self._sortierknopf_beschriften()

    def _reset_doppelklick(self, _ereignis: object = None) -> str:
        """Doppelklick auf den runden R-Button setzt alles auf den Start zurueck."""
        self._alles_zuruecksetzen()
        return "break"

    def _alles_zuruecksetzen(self) -> None:
        """Setzt Vorschau, Player, Ordner, Fortschritt und alle Knoepfe zurueck."""
        # Waehrend Analyse oder Sortierung nichts anfassen: der Lauf schreibt
        # sonst sofort wieder in Tabelle und Fortschritt.
        if self._laeuft:
            return
        self._sortiert_aktiv = False
        self._sortierknopf_faerben(False)
        self._vorschau_verwerfen()
        self._quelle = None
        self._ziel = None
        self._quelle_var.set("")
        self._ziel_var.set("")
        self._player_zeit_var.set("0:00 / 0:00")
        self._player_lautstaerke.set(80)
        self._audio.lautstaerke_setzen(0.8)
        self._dateianzahl_zeigen()
        self._aktionen_faerben()
        self._pdf_knopf_aktualisieren()

    def _optionen_umschalten(self) -> None:
        """Oeffnet oder schliesst das schwebende Options-Panel."""
        if self._optionen_offen:
            self._optionen_schliessen()
        else:
            self._optionen_oeffnen()

    def _optionen_oeffnen(self) -> None:
        panel = self._optionen_panel
        if panel is None or self._optionen_offen:
            return
        self._optionen_offen = True
        self._knopf_optionen.configure(text=t("optionen_auf"))
        panel.place(relx=1.0, x=-20, y=self._optionen_hoehe(), anchor="ne")
        panel.lift()

    def _optionen_hoehe(self) -> int:
        """Abstand vom Fensterrand bis unterhalb des Options-Buttons."""
        try:
            unten = (
                self._knopf_optionen.winfo_rooty()
                + self._knopf_optionen.winfo_height()
                - self.winfo_rooty()
            )
        except Exception:
            return 96
        return max(0, unten + 8)

    def _optionen_schliessen(self) -> None:
        panel = self._optionen_panel
        self._optionen_offen = False
        self._knopf_optionen.configure(text=t("optionen_zu"))
        if panel is not None:
            panel.place_forget()

    def _optionen_klick(self, ereignis: object) -> None:
        """Schliesst das Panel, schluckt aber den Hilfe-Klick nicht."""
        widget = getattr(ereignis, "widget", None)
        if self._liegt_in(widget, self._knopf_hilfe):
            if self._optionen_offen:
                self._optionen_schliessen()
            # Sofort oeffnen: der erste Klick darf nicht am Panel haengen.
            self._hilfe_oeffnen()
            return
        if not self._optionen_offen:
            return
        for fenster in (self._knopf_optionen, self._optionen_panel):
            if fenster is not None and self._liegt_in(widget, fenster):
                return
        self._optionen_schliessen()

    @staticmethod
    def _liegt_in(widget: object, eltern: object) -> bool:
        """Prueft, ob widget das Element eltern selbst oder ein Kind davon ist."""
        while widget is not None:
            if widget is eltern:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _note_umschalten(self) -> None:
        """Aktiviert die Noten-Auswahl und verwirft eine veraltete Vorschau."""
        self._note_auswahl.configure(
            state="normal" if self._note_var.get() else "disabled"
        )
        self._filter_umschalten()

    def _haupt_modus(self) -> int:
        """Gewaehlter Hauptordner-Modus (0 keine, 1 Genres, 2 eigene)."""
        try:
            return haupt_modi().index(self._haupt_modus_var.get())
        except ValueError:
            return HAUPTORDNER_AUTO

    def _note_modus(self) -> int:
        """Gewaehlter Notenmodus als stabiler Index, unabhaengig von der Sprache."""
        try:
            return note_modi().index(self._note_modus_var.get())
        except ValueError:
            return 0

    def _eigene_liste(self) -> List[str]:
        return [
            teil.strip() for teil in self._eigene_var.get().split(",") if teil.strip()
        ]

    def _hauptordner_umschalten(self) -> None:
        """Zeigt das Feld fuer eigene Ordner nur bei Modus 3."""
        modus = self._haupt_modus()
        if modus == HAUPTORDNER_EIGENE:
            self._eigene_rahmen.grid()
        else:
            self._eigene_rahmen.grid_remove()
        haupt_modus_speichern(modus)
        self._filter_umschalten()

    def _eigene_eingabe_geaendert(self, _ereignis: object = None) -> None:
        """Verwirft die Vorschau und speichert eigene Ordner verzoegert."""
        self._vorschau_verwerfen()
        if self._eigene_auftrag is not None:
            try:
                self.after_cancel(self._eigene_auftrag)
            except Exception:
                pass
        self._eigene_auftrag = self.after(600, self._eigene_speichern)

    def _eigene_speichern(self) -> None:
        self._eigene_auftrag = None
        konfig_speichern(self._eigene_var.get())

    def _zusatz_eingabe_geaendert(self, _ereignis: object = None) -> None:
        """Uebernimmt neue Endungen sofort und speichert sie verzoegert."""
        zusatz_endungen_setzen(self._zusatz_var.get())
        self._filter_umschalten()
        if self._zusatz_auftrag is not None:
            try:
                self.after_cancel(self._zusatz_auftrag)
            except Exception:
                pass
        self._zusatz_auftrag = self.after(600, self._zusatz_speichern)

    def _zusatz_speichern(self) -> None:
        self._zusatz_auftrag = None
        zusatz_endungen_speichern(self._zusatz_var.get())

    def _sprache_wechseln(self, name: str) -> None:
        """Wechselt die Anzeigesprache sofort und speichert sie dauerhaft."""
        global SPRACHE
        if name not in TEXTE:
            return
        # Auswahl vor dem Sprachwechsel merken: die Listen sind uebersetzt.
        haupt_index = self._haupt_modus()
        note_texte = note_modi()
        note_index = (
            note_texte.index(self._note_modus_var.get())
            if self._note_modus_var.get() in note_texte
            else 0
        )
        SPRACHE = name
        self._sprache_var.set(name)
        sprache_speichern(name)
        self._sprache_anwenden(haupt_index, note_index)

    def _sprache_anwenden(self, haupt_index: int, note_index: int) -> None:
        """Aktualisiert alle sichtbaren Texte ohne Neustart."""
        self._knopf_optionen.configure(
            text=t("optionen_auf") if self._optionen_offen else t("optionen_zu")
        )
        self._knopf_hilfe.configure(text="? " + t("hilfe"))
        if self._hilfe_fenster is not None:
            try:
                if self._hilfe_fenster.winfo_exists():
                    self._hilfe_fenster.sprache_aktualisieren()
                else:
                    self._hilfe_fenster = None
            except Exception:
                self._hilfe_fenster = None
        self._label_ordner.configure(text=t("ordner"))
        self._label_quelle.configure(text=t("quelle"))
        self._label_ziel.configure(text=t("ziel"))
        self._quelle_eingabe.configure(placeholder_text=t("quelle_platzhalter"))
        self._ziel_eingabe.configure(placeholder_text=t("ziel_platzhalter"))
        self._knopf_quelle.configure(text=t("quelle_waehlen"))
        self._knopf_ziel.configure(text=t("ziel_waehlen"))
        self._label_optionen.configure(text=t("optionen"))
        self._radio_kopieren.configure(text=t("kopieren"))
        self._radio_verschieben.configure(text=t("verschieben"))
        self._audio_kasten.configure(text=t("audio_sortieren"))
        self._label_grenze.configure(text=t("loop_grenze"))
        self._preset_kasten.configure(text=t("presets_sortieren"))
        self._midi_kasten.configure(text=t("midi_sortieren"))
        self._note_kasten.configure(text=t("note"))
        self._label_zusatz.configure(text=t("zusatz"))
        self._label_eigene.configure(text=t("eigene"))
        self._label_hinweis.configure(text=t("hinweis"))
        self._knopf_vorschau.configure(text=t("vorschau"))
        self._sortierknopf_beschriften()
        if hasattr(self, "_knopf_pdf"):
            self._knopf_pdf.configure(text=t("pdf_button"))
        if self._player_modus == "hinweis":
            self._player_text_var.set(t("player_hinweis"))
        elif self._player_modus == "nur_audio":
            self._player_text_var.set(t("player_nur_audio"))
        elif self._player_modus == "fehler":
            self._player_text_var.set(t("player_fehler"))
        self._hauptordner_auswahl.configure(values=haupt_modi())
        self._haupt_modus_var.set(haupt_modi()[haupt_index])
        self._note_auswahl.configure(values=note_modi())
        self._note_modus_var.set(note_modi()[note_index])
        for spalte, schluessel in (
            ("behalten", "spalte_behalten"),
            ("dateiname", "spalte_name"),
            ("zielordner", "spalte_ziel"),
            ("genre", "spalte_genre"),
            ("dauer", "spalte_dauer"),
        ):
            # Die Checkbox-Spalte braucht keine Beschriftung; das Handbuch erklaert sie.
            self._tabelle.heading(
                spalte,
                text="☐" if spalte == "behalten" else t(schluessel),
            )
        if hasattr(self, "_schrift_tabelle_kopf"):
            self._spalten_neu_planen()
        self._pdf_knopf_aktualisieren()
        self._dateianzahl_zeigen()

    def _filter_umschalten(self) -> None:
        """Verwirft die Vorschau, wenn sich die Auswahl der Dateitypen aendert."""
        self._zusatz_umschalten()
        self._grenze_umschalten()
        self._vorschau_verwerfen()
        self._dateianzahl_zeigen()

    def _grenze_umschalten(self) -> None:
        """Aktiviert das Zeitfeld nur bei aktiver Audio-Checkbox."""
        eingabe = getattr(self, "_grenze_eingabe", None)
        if eingabe is None:
            return
        eingabe.configure(state="normal" if self._audio_var.get() else "disabled")

    def _grenze_eingabe_geaendert(self, _ereignis: object = None) -> None:
        """Uebernimmt die Grenze sofort, verwirft die Vorschau und speichert."""
        global LOOP_AB_SEKUNDEN
        LOOP_AB_SEKUNDEN = _sekunden_lesen(self._grenze_var.get())
        self._filter_umschalten()
        if self._grenze_auftrag is not None:
            try:
                self.after_cancel(self._grenze_auftrag)
            except Exception:
                pass
        self._grenze_auftrag = self.after(600, self._grenze_speichern)

    def _grenze_speichern(self) -> None:
        self._grenze_auftrag = None
        self._grenze_var.set(loop_grenze_anzeige(LOOP_AB_SEKUNDEN))
        loop_grenze_speichern()

    def _zusatz_umschalten(self) -> None:
        """Aktiviert das Endungsfeld nur bei aktiver Preset-Checkbox."""
        zustand = "normal" if self._preset_var.get() else "disabled"
        self._zusatz_eingabe.configure(state=zustand)

    def _dateianzahl_zeigen(self) -> None:
        if self._quelle is None:
            self._anzahl_var.set(t("anzahl_leer"))
            return
        mit_samples = bool(self._audio_var.get())
        mit_presets = bool(self._preset_var.get())
        mit_midi = bool(self._midi_var.get())
        if not mit_samples and not mit_presets and not mit_midi:
            self._anzahl_var.set(t("anzahl_auswahl"))
            return
        try:
            samples, presets, midis = sammle_alle(
                self._quelle, self._ziel, mit_samples, mit_presets, mit_midi
            )
        except Exception:
            samples, presets, midis = [], [], []
        if not samples and not presets and not midis:
            self._anzahl_var.set(t("anzahl_nichts"))
            return
        teile: List[str] = []
        if mit_samples:
            teile.append(t("samples_n", n=len(samples)))
        if mit_presets:
            teile.append(t("presets_n", n=len(presets)))
        if mit_midi:
            teile.append(t("midis_n", n=len(midis)))
        self._anzahl_var.set(
            t("gefunden", teile=t("und").join(teile))
        )

    def _bedienung(self, aktiv: bool) -> None:
        zustand = "normal" if aktiv else "disabled"
        for knopf in (
            self._knopf_quelle,
            self._knopf_ziel,
            self._knopf_vorschau,
            self._knopf_sortieren,
        ):
            knopf.configure(state=zustand)
        self._aktionen_faerben()
        for element in (
            self._radio_kopieren,
            self._radio_verschieben,
            self._audio_kasten,
            self._preset_kasten,
            self._midi_kasten,
            self._note_kasten,
        ):
            element.configure(state=zustand)
        for element in (self._hauptordner_auswahl, self._eigene_eingabe):
            element.configure(state=zustand)
        self._zusatz_eingabe.configure(
            state="normal" if (aktiv and self._preset_var.get()) else "disabled"
        )
        eingabe = getattr(self, "_grenze_eingabe", None)
        if eingabe is not None:
            eingabe.configure(
                state="normal" if (aktiv and self._audio_var.get()) else "disabled"
            )
        self._note_auswahl.configure(
            state="normal" if (aktiv and self._note_var.get()) else "disabled"
        )

    def _signatur_aktuell(
        self,
    ) -> Tuple[str, str, bool, bool, bool, bool, int, int, str]:
        """Kennzeichnet Ordner, Dateitypen, Noten- und Hauptordner-Auswahl.

        Nur stabile Werte speichern: Der sichtbare Notenmodus ist uebersetzt
        und wuerde bei einem Sprachwechsel die gueltige Vorschau verwerfen.
        """
        return (
            str(self._quelle),
            str(self._ziel),
            bool(self._audio_var.get()),
            bool(self._preset_var.get()),
            bool(self._midi_var.get()),
            bool(self._note_var.get()),
            self._note_modus(),
            self._haupt_modus(),
            self._eigene_var.get(),
        )

    def _vorschau_gueltig(self) -> bool:
        return (
            bool(self._eintraege)
            and self._signatur is not None
            and self._signatur == self._signatur_aktuell()
        )

    def _pdf_knopf_aktualisieren(self) -> None:
        """Aktiviert den PDF-Button nur bei einer gueltigen Vorschau."""
        knopf = getattr(self, "_knopf_pdf", None)
        if knopf is None:
            return
        aktiv = self._vorschau_gueltig() and not self._laeuft
        try:
            knopf.configure(state="normal" if aktiv else "disabled")
            knopf.configure(**(STIL_GOLD if aktiv else STIL_SILBER))
        except Exception:
            pass

    def _vorschau_pdf_speichern(self) -> None:
        """Fragt nach einem Speicherort und schreibt die Vorschau als PDF."""
        if not self._vorschau_gueltig():
            return
        vortext = t("pdf_dateiname_vortext")
        quelle = self._quelle.name if self._quelle is not None else ""
        ordner = dateinamen_bereinigen(quelle)
        if ordner:
            dateiname = f"{vortext} - {ordner}.pdf"
        else:
            dateiname = f"{vortext}.pdf"
        pfad = filedialog.asksaveasfilename(
            parent=self,
            title=t("pdf_speichern"),
            defaultextension=".pdf",
            initialfile=dateiname,
            filetypes=[(t("pdf_dateityp"), "*.pdf")],
        )
        if not pfad:
            return
        try:
            vorschau_pdf_schreiben(Path(pfad), list(self._eintraege))
        except Exception as ausnahme:
            messagebox.showerror(
                PROGRAMM_NAME, t("pdf_fehler") + "\n" + str(ausnahme)
            )

    def _ordner_pruefen(self) -> bool:
        if self._quelle is None:
            messagebox.showwarning(PROGRAMM_NAME, t("warn_quelle"))
            return False
        if self._ziel is None:
            messagebox.showwarning(PROGRAMM_NAME, t("warn_ziel"))
            return False
        if not self._quelle.is_dir():
            messagebox.showwarning(PROGRAMM_NAME, t("warn_quelle_weg"))
            return False
        if not self._ziel.is_dir():
            messagebox.showwarning(PROGRAMM_NAME, t("warn_ziel_weg"))
            return False
        if (
            not self._audio_var.get()
            and not self._preset_var.get()
            and not self._midi_var.get()
        ):
            messagebox.showwarning(
                PROGRAMM_NAME, t("warn_auswahl")
            )
            return False
        try:
            if self._quelle.resolve() == self._ziel.resolve():
                messagebox.showwarning(
                    PROGRAMM_NAME,
                    t("warn_identisch"),
                )
                return False
        except OSError:
            pass
        return True

    def _vorschau_starten(self) -> None:
        if self._laeuft:
            return
        if not self._ordner_pruefen():
            return
        self._sortiert_aktiv = False
        self._rest_modus = False
        self._sortierknopf_faerben(False)
        self._sortierknopf_beschriften()
        self._vorschau_aktiv = True
        self._tabelle_leeren()
        self._starte(self._vorschau_arbeit)
        self._vorschauknopf_faerben(True)

    def _sortieren_starten(self) -> None:
        if self._laeuft:
            return
        if not self._ordner_pruefen():
            return
        if self._rest_modus and not self._eintraege:
            return
        self._sortiert_aktiv = True
        self._starte(self._sortieren_arbeit)
        self._sortierknopf_faerben(True)

    # -- Nachrichten zwischen Arbeiter und Oberflaeche ----------------------

    def _starte(self, arbeit: Callable[[], None]) -> None:
        # Wiedergabe vorher stoppen, damit keine Datei blockiert bleibt.
        self._wiedergabe_zuruecksetzen()
        konfig_speichern(self._eigene_var.get())
        self._laeuft = True
        self._bedienung(False)
        self._pdf_knopf_aktualisieren()
        self._fortschritt.set(0.0)
        self._prozent_var.set(t("prozent", p=0))
        faden = threading.Thread(target=arbeit, daemon=True)
        faden.start()
        self.after(80, self._nachrichten_abholen)

    def _melden(self, nachricht: dict) -> None:
        self._meldungen.put(nachricht)

    def _nachrichten_abholen(self) -> None:
        while True:
            try:
                nachricht = self._meldungen.get_nowait()
            except queue.Empty:
                break
            self._nachricht_verarbeiten(nachricht)
        if self._laeuft:
            self.after(80, self._nachrichten_abholen)

    def _nachricht_verarbeiten(self, nachricht: dict) -> None:
        art = nachricht.get("art")
        if art == "fortschritt":
            wert = float(nachricht.get("wert", 0.0))
            self._fortschritt.set(wert)
            self._prozent_var.set(t("prozent", p=int(round(100 * wert))))
        elif art == "tabelle":
            self._tabelle_fuellen(nachricht.get("eintraege", []))
        elif art == "fertig":
            self._abschluss(nachricht)

    def _tabelle_leeren(self) -> None:
        self._zeilen_dateien.clear()
        for eintrag in self._tabelle.get_children():
            self._tabelle.delete(eintrag)
        self._pdf_knopf_aktualisieren()

    def _tabelle_fuellen(self, eintraege: Sequence[SortierEintrag]) -> None:
        self._tabelle_leeren()
        for nummer, eintrag in enumerate(eintraege):
            markierung = "gerade" if nummer % 2 == 0 else "ungerade"
            zeile = str(nummer)
            self._zeilen_dateien[zeile] = eintrag
            self._tabelle.insert(
                "",
                "end",
                iid=zeile,
                values=(
                    "☑" if eintrag.nicht_sortieren else "☐",
                    eintrag.quelle.name,
                    ("✎ " if eintrag.ziel_manuell else "")
                    + _zielordner_anzeige(eintrag),
                    _genre_anzeige(eintrag),
                    (
                        t("preset_anzeige", synth=eintrag.synth.replace("_", " "))
                        if eintrag.art == "preset"
                        else (
                            t("midi_anzeige")
                            if eintrag.art == "midi"
                            else _dauer_anzeige(eintrag.dauer)
                        )
                    ),
                ),
                tags=(markierung,),
            )
        self._pdf_knopf_aktualisieren()
        self._sortierknopf_beschriften()

    # -- Spaltenbreiten: rechte Spalte fest, innere proportional -----------

    def _spaltenmasse(
        self,
    ) -> Tuple[int, Dict[str, int], Dict[str, int]]:
        """Feste Samplelaenge, Mindest- und Wunschbreiten der Ueberschriften."""
        return _spaltenmasse_fuer(self._schrift_tabelle_kopf)

    def _spalten_neu_planen(self) -> None:
        """Berechnet die Breiten fuer die aktuelle Sprache neu."""
        (
            self._dauer_breite,
            self._spalten_minimum,
            self._spalten_ziel,
        ) = self._spaltenmasse()
        self._tabellenbreiten_setzen()

    def _tabellenbreiten_setzen(self) -> None:
        """Passt alle Spalten exakt in die Tabellenbreite ein."""
        if self._spalten_sperre:
            return
        breite = self._tabelle.winfo_width()
        if breite <= 100:
            return
        # Innenbreite: die Tabellenbreite minus 2 px Rahmen je Seite,
        # damit die Spalten den sichtbaren Bereich exakt ausfuellen.
        verfuegbar = max(360, breite - 4)
        dauer = self._dauer_breite
        behalten = TABELLE_BEHALTEN_BREITE
        rest = max(320, verfuegbar - dauer - behalten)
        mindest = self._spalten_minimum
        gewichte = {
            spalte: wert
            for spalte, wert in self._spalten_ziel.items()
            if spalte != "behalten"
        }
        breiten = _breiten_verteilen(gewichte, rest, mindest)
        breiten["behalten"] = behalten
        self._spalten_sperre = True
        try:
            for spalte, wert in breiten.items():
                if spalte == "behalten":
                    continue
                self._tabelle.column(
                    spalte, width=wert, minwidth=mindest[spalte]
                )
            self._tabelle.column(
                "behalten",
                width=behalten,
                minwidth=behalten,
                anchor="center",
                stretch=False,
            )
            self._tabelle.column(
                "dauer", width=dauer, minwidth=dauer
            )
        finally:
            self._spalten_sperre = False
        self._spalten_breiten = dict(breiten)
        self._spalten_breiten["dauer"] = dauer

    def _tabellen_groesse(self, _ereignis: object = None) -> None:
        """Haelt die Spalten bei jeder Fensterbreite passend."""
        self._tabellenbreiten_setzen()

    def _trenner_index(self, x: int) -> int:
        """Index des naechsten Trennstrichs zwischen den linken Spalten."""
        summe = 0
        bestes = 10 ** 9
        index = 0
        for nummer, (spalte, _schluessel) in enumerate(TABELLE_SPALTEN[:-1]):
            summe += int(self._tabelle.column(spalte, "width"))
            abstand = abs(summe - x)
            if abstand < bestes:
                bestes = abstand
                index = nummer + 1
        return index

    def _trenner_gesperrt(self, x: int) -> bool:
        """True fuer den Trennstrich direkt vor der festen Samplelaenge."""
        if self._trenner_index(x) >= len(TABELLE_SPALTEN) - 1:
            return True
        return self._tabelle.identify_column(x) == "#%d" % len(TABELLE_SPALTEN)

    def _tabellen_trenner_sperre(self, ereignis: object) -> Optional[str]:
        """Sperrt die letzte Linie und startet das eigene Ziehen links."""
        try:
            x = int(ereignis.x)
            y = int(ereignis.y)
            region = self._tabelle.identify_region(x, y)
        except Exception:
            return None
        if region != "separator":
            return None
        index = self._trenner_index(x)
        if index >= len(TABELLE_SPALTEN) - 1:
            return "break"
        # Ab hier zieht die Anwendung selbst: die Gesamtbreite bleibt
        # konstant, damit die Samplelaenge rechts nie verschoben wird.
        self._zug_trenner = index
        self._zug_x = x
        self._zug_breiten = {
            spalte: int(self._tabelle.column(spalte, "width"))
            for spalte, _schluessel in TABELLE_SPALTEN[:-1]
        }
        return "break"

    def _tabellen_trenner_zug(self, ereignis: object) -> Optional[str]:
        """Zieht zwei Nachbarspalten und haelt die Gesamtbreite fest."""
        if self._zug_trenner is None:
            return None
        try:
            x = int(ereignis.x)
        except Exception:
            return None
        k = self._zug_trenner
        links = TABELLE_SPALTEN[k - 1][0]
        rechts = TABELLE_SPALTEN[k][0]
        mindest = self._spalten_minimum
        links_breite, rechts_breite = _zug_breiten_fuer(
            self._zug_breiten, mindest, links, rechts, x - self._zug_x
        )
        self._spalten_sperre = True
        try:
            self._tabelle.column(
                links, width=links_breite, minwidth=mindest[links]
            )
            self._tabelle.column(
                rechts, width=rechts_breite, minwidth=mindest[rechts]
            )
        finally:
            self._spalten_sperre = False
        return "break"

    def _tabellen_trenner_cursor(self, ereignis: object) -> Optional[str]:
        """Zeigt auf der gesperrten Trennlinie keinen Verschiebe-Cursor."""
        try:
            x = int(ereignis.x)
            y = int(ereignis.y)
            region = self._tabelle.identify_region(x, y)
        except Exception:
            return None
        if region != "separator" or not self._trenner_gesperrt(x):
            return None
        self._tabelle.configure(cursor="")
        return "break"

    def _tabellen_trenner(self, ereignis: object) -> None:
        """Beendet das eigene Ziehen und sichert die Samplelaenge rechts."""
        if self._zug_trenner is None:
            return
        self._zug_trenner = None
        self._zug_breiten = {}
        breiten: Dict[str, int] = {}
        for spalte, _schluessel in TABELLE_SPALTEN[:-1]:
            breiten[spalte] = int(self._tabelle.column(spalte, "width"))
        self._spalten_ziel = breiten
        self._spalten_sperre = True
        try:
            self._tabelle.column(
                "dauer", width=self._dauer_breite, minwidth=self._dauer_breite
            )
        finally:
            self._spalten_sperre = False

    def _abschluss(self, nachricht: dict) -> None:
        rest = list(nachricht.get("rest") or [])
        if nachricht.get("sortiert"):
            # Uebrige Dateien starten ohne Haekchen in die naechste Runde,
            # damit "Rest sortieren" sie beim naechsten Lauf erfasst.
            for eintrag in rest:
                eintrag.nicht_sortieren = False
            self._rest_modus = bool(rest)
            self._eintraege = rest
            self._signatur = self._signatur_aktuell() if rest else None
            if rest:
                self._tabelle_fuellen(rest)
                self._anzahl_var.set(t("rest_anzahl", n=len(rest)))
            else:
                self._tabelle_leeren()
            self._sortierknopf_beschriften()
            self._sortierknopf_faerben(False)
        self._laeuft = False
        self._bedienung(True)
        self._pdf_knopf_aktualisieren()
        self._fortschritt.set(1.0)
        self._prozent_var.set(t("prozent", p=100))

        titel = nachricht.get("titel", "Fertig.")
        detail = nachricht.get("detail", "")
        fehler = list(nachricht.get("fehler") or [])
        kennzeichnung = titel + (" " + detail if detail else "")

        if nachricht.get("dialog", True):
            text = kennzeichnung
            if fehler:
                text += "\n\n" + t("nicht_verarbeitet")
                for eintrag in fehler[:10]:
                    text += "\n• " + eintrag
                if len(fehler) > 10:
                    text += "\n" + t("weitere", n=len(fehler) - 10)
                messagebox.showwarning(PROGRAMM_NAME, text)
            else:
                messagebox.showinfo(PROGRAMM_NAME, text)

    # -- Arbeiter im Hintergrund -------------------------------------------

    def _vorschau_arbeit(self) -> None:
        try:
            haupt_modus = self._haupt_modus()
            eigene = self._eigene_liste()
            samples, presets, midis = sammle_alle(
                self._quelle,
                self._ziel,
                bool(self._audio_var.get()),
                bool(self._preset_var.get()),
                bool(self._midi_var.get()),
            )
            if not samples and not presets and not midis:
                self._melden({"art": "tabelle", "eintraege": []})
                self._melden(
                    {
                        "art": "fertig",
                        "titel": t("anzahl_nichts"),
                        "detail": "",
                        "dialog": False,
                    }
                )
                return

            plan = OrdnerPlan(self._ziel)
            eintraege, fehler = analysiere_alle(
                samples,
                presets,
                self._melden,
                plan,
                haupt_modus,
                self._quelle,
                bool(self._note_var.get()),
                self._note_modus_var.get() == NOTE_MODUS_ALLE,
                midis,
                eigene,
            )
            # Alphabetisch nach Zielordner, damit die Vorschau uebersichtlich
            # bleibt; Dateien mit gleichem Ziel bleiben nach Namen sortiert.
            eintraege = sorted(eintraege, key=_eintrag_sortierschluessel)
            self._eintraege = eintraege
            self._signatur = self._signatur_aktuell()
            self._melden({"art": "tabelle", "eintraege": list(eintraege)})

            if fehler:
                detail = t("vorschau_teilfehler", n=len(fehler))
            else:
                detail = ""
            self._melden(
                {
                    "art": "fertig",
                    "titel": t("vorschau_fertig", n=len(eintraege)),
                    "detail": detail,
                    "fehler": fehler,
                    "dialog": False,
                }
            )
        except Exception as ausnahme:
            self._melden(
                {
                    "art": "fertig",
                    "titel": t("vorschau_fehler"),
                    "detail": str(ausnahme),
                    "fehler": [str(ausnahme)],
                    "dialog": True,
                }
            )

    def _sortieren_arbeit(self) -> None:
        try:
            fehler: List[str] = []
            verschieben = self._modus_var.get() == "verschieben"
            haupt_modus = self._haupt_modus()
            eigene = self._eigene_liste()
            plan = OrdnerPlan(self._ziel)

            if self._rest_modus and self._eintraege:
                eintraege = list(self._eintraege)
                self._melden(
                    {"art": "status", "text": t("rest_sortieren")}
                )
            elif self._vorschau_gueltig():
                eintraege = list(self._eintraege)
                self._melden(
                    {"art": "status", "text": t("vorschau_nutzen")}
                )
            else:
                samples, presets, midis = sammle_alle(
                    self._quelle,
                    self._ziel,
                    bool(self._audio_var.get()),
                    bool(self._preset_var.get()),
                    bool(self._midi_var.get()),
                )
                if not samples and not presets and not midis:
                    self._melden(
                        {
                            "art": "fertig",
                            "titel": t("anzahl_nichts"),
                            "detail": "",
                            "dialog": False,
                        }
                    )
                    return
                eintraege, fehler = analysiere_alle(
                    samples,
                    presets,
                    self._melden,
                    plan,
                    haupt_modus,
                    self._quelle,
                    bool(self._note_var.get()),
                    self._note_modus_var.get() == NOTE_MODUS_ALLE,
                    midis,
                    eigene,
                )
                eintraege = sorted(eintraege, key=_eintrag_sortierschluessel)
                self._eintraege = eintraege
                self._signatur = self._signatur_aktuell()
                self._melden({"art": "tabelle", "eintraege": list(eintraege)})

            gesamt = len(eintraege)
            rest = [eintrag for eintrag in eintraege if eintrag.nicht_sortieren]

            if gesamt == 0:
                self._melden(
                    {
                        "art": "fertig",
                                                    "titel": t("nichts_zu_sortieren"),
                        "detail": "",
                        "fehler": fehler,
                        "dialog": False,
                    }
                )
                return

            erledigt, bereits, neue_fehler = sortiere_dateien(
                eintraege, self._ziel, verschieben, self._melden
            )
            fehler.extend(neue_fehler)

            wort = t("verschoben") if verschieben else t("kopiert")
            teile: List[str] = []
            if bereits:
                teile.append(t("bereits", n=bereits))
            if fehler:
                teile.append(t("nicht_sortiert", n=len(fehler)))
            detail = "(%s)" % ", ".join(teile) if teile else ""

            # Nach dem Sortieren ist die Vorschau verbraucht: neu einlesen.
            self._eintraege = []
            self._signatur = None

            self._melden(
                {
                    "art": "fertig",
                    "titel": t(
                        "fertig_eins" if erledigt == 1 else "fertig",
                        n=erledigt,
                        wort=wort,
                    ),
                    "detail": detail,
                    "fehler": fehler,
                    "rest": list(rest),
                    "sortiert": True,
                    "dialog": True,
                }
            )
        except Exception as ausnahme:
            self._melden(
                {
                    "art": "fertig",
                    "titel": t("sortier_fehler"),
                    "detail": str(ausnahme),
                    "fehler": [str(ausnahme)],
                    "dialog": True,
                }
            )

    # -- Mini-Player: Wiedergabe und Steuerung -------------------------------

    def _tabellen_klick(self, _ereignis: object = None) -> None:
        """Markiert die gewaehlte Zeile, startet aber noch keine Wiedergabe."""
        auswahl = self._tabelle.selection()
        eintrag = self._zeilen_dateien.get(auswahl[0]) if auswahl else None
        if eintrag is None:
            return
        if not self._audio.laeuft:
            self._player_text_var.set(eintrag.quelle.name)
            self._player_gestoppt = False
            self._aktionen_faerben()

    def _tabellen_auswahl_klick(self, ereignis: object = None) -> Optional[str]:
        """Schaltet die Checkbox "Nicht sortieren" in der ersten Spalte um."""
        if self._laeuft:
            return None
        try:
            x = int(getattr(ereignis, "x", 0))
            y = int(getattr(ereignis, "y", 0))
            region = self._tabelle.identify_region(x, y)
            spalte = self._tabelle.identify_column(x)
            zeile = self._tabelle.identify_row(y)
        except Exception:
            return None
        if region != "cell" or spalte != "#1" or not zeile:
            return None
        eintrag = self._zeilen_dateien.get(zeile)
        if eintrag is None:
            return None
        eintrag.nicht_sortieren = not eintrag.nicht_sortieren
        self._tabelle.set(
            zeile,
            "behalten",
            "☑" if eintrag.nicht_sortieren else "☐",
        )
        return "break"

    def _zielordner_bearbeiten(self, zeile: Optional[str] = None) -> None:
        """Oeffnet das editierbare Zielordner-Dropdown fuer die Auswahl."""
        if self._ziel is None or not self._ziel.is_dir():
            messagebox.showwarning(PROGRAMM_NAME, t("warn_ziel"))
            return
        auswahl = list(self._tabelle.selection())
        if zeile and zeile not in auswahl:
            self._tabelle.selection_set(zeile)
            auswahl = [zeile]
        eintraege = [
            self._zeilen_dateien[nummer]
            for nummer in auswahl
            if nummer in self._zeilen_dateien
        ]
        if not eintraege:
            return
        dialog = ZielOrdnerDialog(
            self,
            self._ziel,
            eintraege[0].ziel_manuell,
            len(eintraege),
        )
        self.wait_window(dialog)
        if dialog.ergebnis is None:
            return
        for eintrag in eintraege:
            eintrag.ziel_manuell = dialog.ergebnis
        self._tabelle_fuellen(self._eintraege)
        self._pdf_knopf_aktualisieren()

    def _tabellen_doppelklick(self, ereignis: object) -> str:
        """Startet per Doppelklick Audio; im Zielordner oeffnet es den Editor."""
        try:
            x = int(getattr(ereignis, "x", 0))
            y = int(getattr(ereignis, "y", 0))
            region = self._tabelle.identify_region(x, y)
            zeile = self._tabelle.identify_row(y)
        except Exception:
            return "break"
        if region not in ("cell", "tree") or not zeile:
            return "break"
        spalte = self._tabelle.identify_column(x)
        spalten = list(self._tabelle["columns"])
        try:
            spaltenname = spalten[int(spalte.lstrip("#")) - 1]
        except (ValueError, IndexError):
            spaltenname = ""
        if spaltenname == "behalten":
            return "break"
        if self._tabelle.selection() != (zeile,):
            self._tabelle.selection_set(zeile)
        if spaltenname == "zielordner":
            self._zielordner_bearbeiten(zeile)
            return "break"
        self._sample_abspielen()
        return "break"

    def _leertaste(self, _ereignis: object = None) -> str:
        """Spielt das markierte Sample ab bzw. stoppt die Wiedergabe."""
        if self._audio.laeuft:
            self._wiedergabe_stoppen()
        else:
            self._sample_abspielen()
        return "break"

    def _sample_abspielen(self) -> None:
        auswahl = self._tabelle.selection()
        eintrag = self._zeilen_dateien.get(auswahl[0]) if auswahl else None
        if eintrag is None:
            return
        if eintrag.art != "sample" or eintrag.quelle.suffix.lower() not in (
            ".wav",
            ".aiff",
        ):
            self._wiedergabe_stoppen(t("player_nur_audio"), "nur_audio")
            return
        self._wiedergabe_start(eintrag.quelle)

    def _wiedergabe_start(self, pfad: Path) -> None:
        self._wiedergabe_stoppen()
        if not MiniPlayer.verfuegbar() or not self._audio.starten(pfad):
            self._wiedergabe_stoppen(t("player_fehler"), "fehler")
            return
        self._player_datei = pfad
        self._player_modus = "datei"
        self._player_text_var.set(pfad.name)
        self._knopf_player.configure(text="⏹")
        self._player_gestoppt = False
        self._aktionen_faerben()
        self._player_fortschritt.set(0.0)
        self._player_zeit_var.set(
            "%s / %s" % (_zeit_text(0.0), _zeit_text(self._audio.dauer))
        )
        self._player_auftrag = self.after(120, self._player_aktualisieren)

    def _wiedergabe_stoppen(
        self, text: Optional[str] = None, modus: str = "hinweis"
    ) -> None:
        """Stoppt die Wiedergabe und setzt Leiste/Zeitanzeige zurueck."""
        if self._player_auftrag is not None:
            try:
                self.after_cancel(self._player_auftrag)
            except Exception:
                pass
            self._player_auftrag = None
        dauer = self._audio.dauer
        self._audio.stoppen()
        knopf = getattr(self, "_knopf_player", None)
        if knopf is not None:
            knopf.configure(text="▶")
            self._player_gestoppt = True
            self._aktionen_faerben()
        fortschritt = getattr(self, "_player_fortschritt", None)
        if fortschritt is not None:
            fortschritt.set(0.0)
        if text is not None:
            self._player_modus = modus
            self._player_text_var.set(text)
        self._player_zeit_var.set(
            "%s / %s" % (_zeit_text(0.0), _zeit_text(dauer) if dauer else "0:00")
        )

    def _wiedergabe_zuruecksetzen(self) -> None:
        """Stoppt die Wiedergabe und zeigt wieder den Vorhoer-Hinweis."""
        self._wiedergabe_stoppen()
        self._player_modus = "hinweis"
        self._player_text_var.set(t("player_hinweis"))

    def _player_aktualisieren(self) -> None:
        """Aktualisiert Fortschritt und Zeit, ohne die Oberflaeche zu blockieren."""
        self._player_auftrag = None
        if not self._audio.laeuft:
            return
        dauer = self._audio.dauer
        position = min(dauer, self._audio.position())
        fortschritt = getattr(self, "_player_fortschritt", None)
        if fortschritt is not None:
            fortschritt.set(position / dauer if dauer > 0 else 0.0)
        self._player_zeit_var.set(
            "%s / %s" % (_zeit_text(position), _zeit_text(dauer))
        )
        if self._audio.beendet():
            self._wiedergabe_stoppen()
            return
        self._player_auftrag = self.after(120, self._player_aktualisieren)

    def _lautstaerke_geaendert(self, wert: float) -> None:
        self._audio.lautstaerke_setzen(float(wert) / 100.0)

    def _hilfe_klick(self, _ereignis: object = None) -> str:
        """Oeffnet das Handbuch direkt beim ersten Druecken des Buttons."""
        if self._optionen_offen:
            self._optionen_schliessen()
        self._hilfe_oeffnen()
        return "break"

    def _hilfe_nach_vorn(self, fenster: "HilfeFenster") -> None:
        """Holt das Handbuch kurzzeitig ganz nach vorne und gibt ihm den Fokus."""
        try:
            if not fenster.winfo_exists():
                return
            fenster.attributes("-topmost", True)
            fenster.lift()
            fenster.focus_force()

            def _topmost_aus() -> None:
                try:
                    if fenster.winfo_exists():
                        fenster.attributes("-topmost", False)
                        # Windows aktiviert beim Zuruecknehmen des Topmost-
                        # Flags das Hauptfenster; Fokus sofort zurueckholen.
                        fenster.lift()
                        fenster.focus_force()
                        def _fokus_zurueck() -> None:
                            try:
                                if fenster.winfo_exists():
                                    fenster.lift()
                                    fenster.focus_force()
                            except Exception:
                                pass

                        fenster.after(40, _fokus_zurueck)
                except Exception:
                    pass

            fenster.after(300, _topmost_aus)
        except Exception:
            pass

    def _hilfe_oeffnen(self) -> None:
        """Oeffnet das Handbuch-Fenster (nur einmal gleichzeitig)."""
        fenster = self._hilfe_fenster
        if fenster is not None and fenster.winfo_exists():
            self._hilfe_nach_vorn(fenster)
            return
        fenster = HilfeFenster(self)
        self._hilfe_fenster = fenster
        # Das neue Fenster zeigt sich selbst, sobald alle CTk-Aufbauereignisse
        # abgeschlossen sind. Kein sofortiges Deiconify dazwischenfunken lassen.

        def _nach_vorn() -> None:
            """Haelt das Handbuch oben, auch nach spaeteren Fokus-Rueckgaben."""
            self._hilfe_nach_vorn(fenster)

        fenster.after(80, _nach_vorn)
        # CustomTkinter gibt den Fokus beim ersten Aufbau verzoegert zurueck;
        # ein zweiter Nachfass-Lauf holt das Handbuch danach nach vorne.
        fenster.after(250, _nach_vorn)

    def _beenden(self) -> None:
        """Stoppt die Wiedergabe sauber und schliesst das Fenster."""
        if self._hilfe_fenster is not None:
            try:
                self._hilfe_fenster.destroy()
            except Exception:
                pass
            self._hilfe_fenster = None
        try:
            self._wiedergabe_stoppen()
        finally:
            self.destroy()


def main() -> None:
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    anwendung = SampleOrganizer()
    anwendung.mainloop()


if __name__ == "__main__":
    main()

