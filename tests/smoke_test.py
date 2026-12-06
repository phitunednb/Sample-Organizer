"""Funktionstest ohne Fenster - laeuft auf Windows, macOS und Linux.

Aufruf aus dem Projektordner:  python tests/smoke_test.py
Kein GUI, keine Aenderung an config.json; alles Laute passiert im Temp-Ordner.
"""

import struct
import sys
import tempfile
import types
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


def aiff_schreiben(
    pfad: Path, daten: np.ndarray, rate: int = 44100, bits: int = 16
) -> None:
    """Schreibt eine AIFF-Datei (PCM, big endian) ohne zusaetzliche Bibliothek.

    soundfile kann AIFF, aber der Test soll genau den eigenen Leser der App
    pruefen - deshalb wird die Datei hier von Hand gebaut.
    """
    roh = np.asarray(daten, dtype=np.float32).ravel()
    if bits == 16:
        rohdaten = np.clip(roh * 32767.0, -32768, 32767).astype(">i2").tobytes()
    elif bits == 24:
        ganz = np.clip(roh * 8388607.0, -8388608, 8388607).astype(">i4")
        rohdaten = b"".join(
            int(wert).to_bytes(4, "big", signed=True)[1:] for wert in ganz
        )
    elif bits == 32:
        ganz = np.clip(roh * 2147483647.0, -2147483648, 2147483647).astype(">i4")
        rohdaten = ganz.tobytes()
    else:
        raise ValueError("AIFF-Test unterstuetzt nur 16/24/32 Bit")
    kanaele = 1
    rahmen = len(roh)

    # 80-Bit IEEE 754 extended fuer die Abtastrate.
    exponent = 16383 + 15
    mantisse = int(rate / (2.0 ** (exponent - 16383)) * (1 << 63))
    rate_bytes = struct.pack(">HQ", exponent, mantisse)

    comm = struct.pack(">hIh", kanaele, rahmen, bits) + rate_bytes
    ssnd = struct.pack(">II", 0, 0) + rohdaten
    form = b"AIFF"
    for kennung, daten_teil in ((b"COMM", comm), (b"SSND", ssnd)):
        form += kennung + struct.pack(">I", len(daten_teil)) + daten_teil
        if len(daten_teil) % 2:
            form += b"\x00"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(b"FORM" + struct.pack(">I", len(form)) + form)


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
        # Feste Sprache: auf einem frischen Rechner (ohne config.json) ist
        # die Oberflaeche englisch, dann wuerden deutsche Texterwartungen
        # weiter unten zufaellig scheitern.
        so.SPRACHE = "Deutsch"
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

        print("\n[6b] AIFF-Leser (eigener Parser)")
        aiff_rate = 44100
        for bits in (16, 24, 32):
            # Ausserhalb von ``quelle``: die AIFF-Dateien sollen nur den Leser
            # pruefen und nicht das Sammeln in [7] veraendern.
            aiff_pfad = root / "AIFF" / ("Loop_%dbit.aiff" % bits)
            signal = np.concatenate(
                [kick(aiff_rate), kick(aiff_rate)[: int(aiff_rate * 0.4)]]
            )
            aiff_schreiben(aiff_pfad, signal, aiff_rate, bits)
            daten, gelesen_rate, kanaele = so._lade_aiff(aiff_pfad)
            dauer = daten.size / float(gelesen_rate)
            erwartet = len(signal) / float(aiff_rate)
            pruefe(
                "AIFF %d Bit gelesen" % bits,
                abs(dauer - erwartet) < 0.01 and kanaele == 1,
                "%.3f s (erwartet %.3f s)" % (dauer, erwartet),
            )
            # Die Dauer allein wuerde auch bei lauter Stille stimmen: die
            # Werte muessen in Form, Vorzeichen und Pegel zum Original passen.
            nah = min(daten.size, signal.size)
            abweichung = float(np.max(np.abs(daten[:nah] - signal[:nah]))) if nah else 1.0
            pruefe(
                "AIFF %d Bit Werte stimmen" % bits,
                abweichung < 1e-3
                and float(np.min(daten)) < -0.5
                and abs(float(np.max(daten)) - float(np.max(signal))) < 1e-3,
                "max. Abweichung %.2e, Minimum %.3f" % (abweichung, float(np.min(daten))),
            )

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

    with tempfile.TemporaryDirectory(prefix="sample_organizer_sort_") as tmp2:
        print("\n[8b] Sortierlauf (kopieren, Kollision, zweiter Lauf)")
        root2 = Path(tmp2)
        quelle2 = root2 / "Pack" / "DnB Pack"
        ziel2 = root2 / "Sortiert"
        probe = {
            "Kick_01.wav": kick(),
            "ClosedHat_01.wav": hat(),
            "Bass_Loop_01.wav": np.concatenate([kick(), hat()]),
        }
        for name, daten in probe.items():
            wav_schreiben(quelle2 / "Samples" / name, daten)

        samples2, _, _ = so.sammle_alle(quelle2, ziel2, True, False, False)
        eintraege2, fehler2 = so.analysiere_alle(
            samples2, [], lambda _n: None, so.OrdnerPlan(ziel2), so.HAUPTORDNER_AUTO
        )
        pruefe("Sortierplan erzeugt", len(eintraege2) == 3, len(eintraege2))
        pruefe("keine Analysefehler", not fehler2, fehler2)

        erledigt, bereits, fehler2 = so.sortiere_dateien(eintraege2, ziel2, False)
        kopiert = sorted(p.relative_to(ziel2).as_posix() for p in ziel2.rglob("*.wav"))
        pruefe("erster Lauf kopiert 3", erledigt == 3 and not bereits, erledigt)
        pruefe("keine Fehler beim Kopieren", not fehler2, fehler2)
        pruefe(
            "Zielordner mit Genre und Art",
            all(
                pfad.startswith("DnB/")
                and ("One-Shots" in pfad or "Loops" in pfad)
                for pfad in kopiert
            ),
            kopiert,
        )
        pruefe("Quelle bleibt erhalten", all(
            (quelle2 / "Samples" / name).is_file() for name in probe
        ))

        erledigt, bereits, fehler2 = so.sortiere_dateien(eintraege2, ziel2, False)
        pruefe(
            "zweiter Lauf ueberspringt Duplikate",
            erledigt == 0 and bereits == 3 and not fehler2,
            "erledigt=%d bereits=%d" % (erledigt, bereits),
        )
        nachher = len(list(ziel2.rglob("*.wav")))
        pruefe("keine Duplikate angelegt", nachher == 3, nachher)

        # Gleicher Name, anderer Inhalt: darf NICHT uebersprungen werden.
        anders = quelle2 / "Samples" / "Kick_01.wav"
        wav_schreiben(anders, kick() * 0.5)
        samples3, _, _ = so.sammle_alle(quelle2, ziel2, True, False, False)
        eintraege3, _ = so.analysiere_alle(
            samples3, [], lambda _n: None, so.OrdnerPlan(ziel2), so.HAUPTORDNER_AUTO
        )
        erledigt, bereits, fehler2 = so.sortiere_dateien(eintraege3, ziel2, False)
        namen = sorted(p.name for p in ziel2.rglob("Kick*.wav"))
        pruefe("andere Datei nicht uebersprungen", erledigt >= 1, erledigt)
        pruefe("neuer Name mit Nummer", any("_01" in name for name in namen), namen)

        print("\n[8c] Verschieben")
        quelle4 = root2 / "Move" / "Pack"
        ziel4 = root2 / "MoveZiel"
        wav_schreiben(quelle4 / "Kick_A.wav", kick())
        samples4, _, _ = so.sammle_alle(quelle4, ziel4, True, False, False)
        eintraege4, _ = so.analysiere_alle(
            samples4, [], lambda _n: None, so.OrdnerPlan(ziel4), so.HAUPTORDNER_AUTO
        )
        erledigt, bereits, fehler4 = so.sortiere_dateien(eintraege4, ziel4, True)
        pruefe("Verschieben erledigt", erledigt == 1 and not fehler4, erledigt)
        pruefe("Quelle danach leer", not list(quelle4.rglob("*.wav")))
        pruefe("Ziel enthaelt Datei", len(list(ziel4.rglob("*.wav"))) == 1)

    print("\n[8d] GUI-Verdrahtung des Sortierlaufs")
    import queue as _queue

    class _FensterAttrappe:
        """Minimales Fenster: nur die Attribute, die _sortieren_arbeit liest."""

        _sortieren_arbeit = so.SampleOrganizer._sortieren_arbeit
        _melden = so.SampleOrganizer._melden
        _vorschau_gueltig = so.SampleOrganizer._vorschau_gueltig
        _signatur_aktuell = so.SampleOrganizer._signatur_aktuell
        _haupt_modus = so.SampleOrganizer._haupt_modus
        _note_modus = so.SampleOrganizer._note_modus
        _eigene_liste = so.SampleOrganizer._eigene_liste

        def __init__(self, quelle: Path, ziel: Path) -> None:
            self._quelle = quelle
            self._ziel = ziel
            self._eintraege = []
            self._signatur = None
            self._rest_modus = False
            self._meldungen = _queue.Queue()
            self._modus_var = types.SimpleNamespace(get=lambda: "kopieren")
            self._audio_var = types.SimpleNamespace(get=lambda: True)
            self._preset_var = types.SimpleNamespace(get=lambda: False)
            self._midi_var = types.SimpleNamespace(get=lambda: False)
            self._note_var = types.SimpleNamespace(get=lambda: False)
            self._note_modus_var = types.SimpleNamespace(get=lambda: so.note_modi()[0])
            self._haupt_modus_var = types.SimpleNamespace(get=lambda: so.haupt_modi()[0])
            self._eigene_var = types.SimpleNamespace(get=lambda: "")

    with tempfile.TemporaryDirectory(prefix="sample_organizer_gui_") as tmp3:
        root3 = Path(tmp3)
        quelle5 = root3 / "Pack" / "House Pack"
        ziel5 = root3 / "Sortiert"
        wav_schreiben(quelle5 / "Kick_G.wav", kick())
        wav_schreiben(quelle5 / "Hat_G.wav", hat())

        fenster = _FensterAttrappe(quelle5, ziel5)
        fenster._sortieren_arbeit()
        meldungen = []
        while True:
            try:
                meldungen.append(fenster._meldungen.get_nowait())
            except _queue.Empty:
                break
        arten = [m.get("art") for m in meldungen]
        fertig = [m for m in meldungen if m.get("art") == "fertig"]
        dateien = sorted(p.name for p in ziel5.rglob("*.wav"))
        pruefe("GUI-Lauf meldet Tabelle", "tabelle" in arten, arten)
        pruefe("GUI-Lauf endet mit fertig", bool(fertig))
        pruefe(
            "GUI-Lauf kopiert 2 Dateien",
            bool(fertig) and len(dateien) == 2,
            dateien,
        )
        pruefe("GUI-Lauf leert Vorschau", not fenster._eintraege)
        pruefe(
            "Mehrzahl korrekt",
            bool(fertig)
            and fertig[-1].get("titel") == "Fertig! 2 Dateien kopiert.",
            fertig[-1].get("titel") if fertig else None,
        )

        # Genau eine Datei: dort muss die Einzahl stehen.
        eine = root3 / "Einzeln" / "Pack"
        ziel6 = root3 / "EinzelnZiel"
        wav_schreiben(eine / "Snare.wav", hat())
        fenster6 = _FensterAttrappe(eine, ziel6)
        fenster6._sortieren_arbeit()
        meldungen6 = []
        while True:
            try:
                meldungen6.append(fenster6._meldungen.get_nowait())
            except _queue.Empty:
                break
        titel6 = [m.get("titel") for m in meldungen6 if m.get("art") == "fertig"]
        pruefe(
            "Einzahl bei genau einer Datei",
            bool(titel6) and titel6[-1] == "Fertig! 1 Datei kopiert.",
            titel6[-1] if titel6 else None,
        )
        # Auch die Sprachen mit eigener Einzahlform muessen stimmen, sonst
        # bleibt z. B. tschechisch "1 souboru" stehen.
        falsche = []
        for sprache in so.SPRACHEN:
            so.SPRACHE = sprache
            text = so.t("fertig_eins", n=1, wort=so.t("kopiert"))
            if "{n}" in text or "{wort}" in text or "1" not in text:
                falsche.append((sprache, text))
        so.SPRACHE = "Deutsch"
        pruefe("Einzahl-Vorlage ueberall", not falsche, falsche[:3])
        pruefe(
            "Tschechisch Einzahl",
            so.TEXTE["Tschechisch (Čeština)"]["fertig_eins"]
            == "Hotovo! {n} soubor {wort}.",
            so.TEXTE["Tschechisch (Čeština)"]["fertig_eins"],
        )

    print("\n[9] Audio-Ausgabe (PortAudio)")
    # Ein CI-Runner hat oft keine Soundkarte. Das ist kein Fehler der App,
    # deshalb nur ein Hinweis - der Player wird auf echtem Geraet geprueft.
    try:
        import sounddevice as sd

        ausgabe = sd.query_devices(kind="output")
        pruefe("sounddevice nutzbar", True, ausgabe.get("name"))
    except Exception as fehler:
        hinweis("sounddevice ohne Ausgabegeraet: %s" % fehler)

    print("\n=== Ergebnis: %d Fehler ===" % len(FEHLER))
    if FEHLER:
        for name in FEHLER:
            print("  FEHLER: %s" % name)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
