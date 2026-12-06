"""Funktionstest ohne Fenster - laeuft auf Windows, macOS und Linux.

Aufruf aus dem Projektordner:  python tests/smoke_test.py
Kein GUI, keine Aenderung an config.json; alles Laute passiert im Temp-Ordner.
"""

import sys
import tempfile
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

import mido
import numpy as np
import soundfile as sf

import sample_organizer as so

FEHLER = []


def pruefe(name: str, bedingung: bool, info: object = "") -> None:
    if bedingung:
        print("  OK    %-34s %s" % (name, info))
    else:
        FEHLER.append(name)
        print("  FEHL  %-34s %s" % (name, info))


def hinweis(text: str) -> None:
    print("  ....  %s" % text)


def wav_schreiben(pfad: Path, daten: np.ndarray, rate: int = 44100) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(pfad), daten.astype(np.float32), rate, subtype="PCM_16")


def kick(rate: int = 44100) -> np.ndarray:
    zeit = np.arange(int(rate * 0.45)) / rate
    huelle = np.exp(-zeit * 18.0)
    return 0.9 * huelle * np.sin(2 * np.pi * 55.0 * zeit)


def hat(rate: int = 44100) -> np.ndarray:
    zeit = np.arange(int(rate * 0.12)) / rate
    rauschen = np.random.default_rng(7).normal(0.0, 1.0, len(zeit))
    return 0.5 * np.exp(-zeit * 40.0) * rauschen


def main() -> int:
    print("=== Sample Organizer - Funktionstest ===")
    hinweis("Plattform: %s, Python %s" % (sys.platform, sys.version.split()[0]))
    hinweis("Ressourcen: %s" % so.ressourcen_pfad("languages.json"))

    with tempfile.TemporaryDirectory(prefix="sample_organizer_test_") as tmp:
        root = Path(tmp)
        quelle = root / "Pack" / "Demo Pack"
        ziel = root / "Sortiert"

        print("\n[1] Ressourcen und Sprachen")
        pruefe(
            "languages.json gefunden",
            so.ressourcen_pfad("languages.json").is_file(),
        )
        so.sprachen_laden()
        pruefe("30 Sprachen geladen", len(so.SPRACHEN) == 30, len(so.SPRACHEN))
        basis = set(so.TEXTE.get(so.SPRACHEN_STANDARD, {}))
        fehlend = {
            name: sorted(basis - set(so.TEXTE.get(name, {})))
            for name in so.SPRACHEN
        }
        fehlend = {k: v for k, v in fehlend.items() if v}
        pruefe("gleiche Textschluessel", not fehlend, len(fehlend))
        ohne_ordner = [
            name
            for name in so.SPRACHEN
            if not so.TEXTE.get(name, {}).get("ordner")
        ]
        pruefe("Text 'ordner' ueberall", not ohne_ordner, ohne_ordner[:3])
        hinweis("Deutsch: %r" % so.TEXTE.get("Deutsch", {}).get("ordner"))

        print("\n[2] Pfade, Zeiten und Einstellungen")
        pruefe(
            "Benutzerordner beschreibbar",
            so.benutzer_daten_ordner().is_dir(),
            so.benutzer_daten_ordner(),
        )
        pruefe(
            "config.json im Benutzerordner",
            so.konfigurations_pfad().parent == so.benutzer_daten_ordner(),
        )
        pruefe("Sekunden lesen", abs(so._sekunden_lesen("1,5") - 1.5) < 1e-9)
        pruefe("Loop-Anzeige", so.loop_grenze_anzeige(1.5) == "1.5",
               so.loop_grenze_anzeige(1.5))
        x, y, b, h = so._arbeitsflaeche(1920, 1080)
        pruefe("Arbeitsflaeche plausibel", b >= 1000 and h >= 600, (x, y, b, h))
        pruefe("Zeitformat", so._zeit_text(61.4) == "1:01")

        print("\n[3] Kopierschutz (gleicher Name, anderer Inhalt)")
        a = root / "a" / "Kick_01.wav"
        a.parent.mkdir(parents=True)
        a.write_bytes(b"AAAABBBB")
        gleich = root / "b" / "Kick_01.wav"
        gleich.parent.mkdir(parents=True)
        gleich.write_bytes(b"AAAABBBB")
        anders = root / "c" / "Kick_01.wav"
        anders.parent.mkdir(parents=True)
        anders.write_bytes(b"AAAACCCC")
        pruefe("gleicher Inhalt = identisch", so.dateien_identisch(a, gleich))
        pruefe(
            "gleicher Name/Groesse, anderer Inhalt",
            not so.dateien_identisch(a, anders),
        )

        print("\n[4] Dateinamen ohne Ueberschreiben")
        belegt = set()
        name1 = so.freier_name(ziel, "Kick.wav", belegt)
        ziel.mkdir(parents=True, exist_ok=True)
        (ziel / "Kick.wav").write_bytes(b"x")
        belegt = set()
        name2 = so.freier_name(ziel, "Kick.wav", belegt)
        pruefe("erster Name frei", name1 == "Kick.wav", name1)
        pruefe("zweiter Name nummeriert", name2 == "Kick_01.wav", name2)

        print("\n[5] Audio-Analyse (Kick und Hat)")
        kick_pfad = quelle / "Kicks" / "Kick_128_Am_01.wav"
        hat_pfad = quelle / "Hats" / "ClosedHat_128_01.wav"
        wav_schreiben(kick_pfad, kick())
        wav_schreiben(hat_pfad, hat())
        for pfad in (kick_pfad, hat_pfad):
            merkmale = so.analysiere(pfad)
            kategorie, ordner = so.klassifiziere(pfad, merkmale)
            pruefe(
                "Analyse %s" % pfad.name,
                bool(ordner) and ":" not in ordner and "\\" not in ordner,
                "%s -> %s / %s" % (kategorie, ordner, merkmale.dauer),
            )
        erneut = so.analysiere(kick_pfad)
        pruefe(
            "Analyse stabil",
            abs(erneut.dauer - so.analysiere(kick_pfad).dauer) < 0.5,
        )

        print("\n[6] MIDI und Presets")
        midi_pfad = quelle / "MIDI" / "Bass_Loop_01.mid"
        midi_pfad.parent.mkdir(parents=True, exist_ok=True)
        datei = mido.MidiFile()
        spur = mido.MidiTrack()
        spur.append(mido.Message("note_on", note=48, velocity=100, time=0))
        spur.append(mido.Message("note_off", note=48, velocity=0, time=480))
        datei.tracks.append(spur)
        datei.save(str(midi_pfad))
        pruefe("MIDI-Note lesbar", str(so._note_aus_midi(midi_pfad)))
        eintrag = so.SortierEintrag(
            midi_pfad, "Bass", "MIDI", "", 1.0, "Tech", "midi"
        )
        pruefe("MIDI-Zielordner", so.ziel_ordner(eintrag) == "MIDI")

        preset_pfad = quelle / "Serum" / "Serum Bass.fxp"
        preset_pfad.parent.mkdir(parents=True, exist_ok=True)
        preset_pfad.write_text("<SerumPreset/>", encoding="utf-8")
        pruefe("Preset erkannt", so.ist_preset(preset_pfad))
        pruefe("WAV ist kein Preset", not so.ist_preset(kick_pfad))

        print("\n[7] Sammeln aller Dateitypen")
        samples, presets, midis = so.sammle_alle(
            quelle, ziel, True, True, True
        )
        pruefe("2 Samples", len(samples) == 2, [p.name for p in samples])
        pruefe("1 Preset", len(presets) == 1, [p.name for p in presets])
        pruefe("1 MIDI", len(midis) == 1, [p.name for p in midis])

        print("\n[8] PDF-Export")
        hinweis("Schriftordner: %s" % so._pdf_schriften_ordner())
        eintraege = [
            so.SortierEintrag(
                kick_pfad, "Kick", "One-Shots/Kicks", "Neuro", 0.84, "Neuro"
            ),
            so.SortierEintrag(
                hat_pfad, "Hats 中文", "One-Shots/Hats", "Techno", 0.31, "Techno"
            ),
            eintrag,
        ]
        pdf = root / "Ordnerliste.pdf"
        so.vorschau_pdf_schreiben(pdf, eintraege)
        pruefe("PDF geschrieben", pdf.is_file() and pdf.stat().st_size > 1000,
               "%d Bytes" % (pdf.stat().st_size if pdf.is_file() else 0))
        from reportlab.pdfbase import pdfmetrics

        schriften = sorted(
            n for n in pdfmetrics.getRegisteredFontNames() if n.startswith("Sample")
        )
        hinweis("registrierte Schriften: %s" % (schriften or "keine (Helvetica)"))

    print("\n[9] Audio-Ausgabe (PortAudio)")
    try:
        import sounddevice as sd

        ausgabe = sd.query_devices(kind="output")
        pruefe("sounddevice nutzbar", True, ausgabe.get("name"))
    except Exception as fehler:
        pruefe("sounddevice nutzbar", False, fehler)

    print("\n=== Ergebnis: %d Fehler ===" % len(FEHLER))
    if FEHLER:
        for name in FEHLER:
            print("  FEHLER: %s" % name)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
