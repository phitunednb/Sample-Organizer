"""Baut das 120-Sekunden-Erklaervideo fuer Sample Organizer.

Bilder: alles aus ``video_images/`` (alphabetisch, PNG/JPG, Dateien mit "_" am
Anfang werden ignoriert) - sonst die vier Handbuchbilder aus ``help_images/``.
Kein Ton, Untertitel fest eingebrannt, zusaetzlich eine .srt-Datei.

Aufruf:  .venv/Scripts/python.exe tools/erklaervideo.py
         .venv/Scripts/python.exe tools/erklaervideo.py --handbuch
         (--handbuch = nur die vier Handbuchbilder, Ergebnis heisst
          Sample_Organizer_Erklaervideo_Handbuch.mp4)
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageChops, ImageDraw, ImageFont

WURZEL = Path(__file__).resolve().parent.parent
BILDQUELLE = WURZEL / "video_images"
HANDBUCH = [
    WURZEL / "help_images" / "help_main.png",
    WURZEL / "help_images" / "help_options.png",
    WURZEL / "help_images" / "help_table_player.png",
    WURZEL / "help_images" / "help_zielordner.png",
]
HANDBUCH_MODUS = "--handbuch" in sys.argv
ENDUNG = "_Handbuch" if HANDBUCH_MODUS else ""
VIDEO = WURZEL / f"Sample_Organizer_Erklaervideo{ENDUNG}.mp4"
UNTERTITEL = WURZEL / f"Sample_Organizer_Erklaervideo{ENDUNG}.de.srt"
LOGO = next(iter(sorted(WURZEL.glob("Logo*.png"))), None)

B, H = 1920, 1080
FPS = 30
INTRO_S, OUTRO_S, GESAMT_S = 6, 10, 120
BILD_BREITE, BILD_HOEHE, BILD_OBEN = 1760, 720, 64
HINTERGRUND = "0x111214"

WEISS = (255, 255, 255)
LEISE = (190, 196, 208)
AKZENT = (255, 176, 32)
SCHRIFT_FETT = "C:/Windows/Fonts/segoeuib.ttf"
SCHRIFT = "C:/Windows/Fonts/segoeui.ttf"

SCHRITTE = [
    ("30 Sprachen", "Afrikaans bis Ungarisch – die Oberfläche spricht deine Sprache."),
    ("Oberfläche", "Portable EXE – kein Setup, kein Konto, kein Internet."),
    ("Oberfläche (EN)", "Dieselbe Oberfläche auf Englisch – gleicher Ablauf."),
    ("Handbuch", "Benutzerhandbuch direkt in der App – sieben Kapitel."),
    ("Optionen", "WAV und AIFF, One-Shot/Loop-Grenze in Sekunden."),
    ("Optionen (EN)", "Copy or move, one-shot limit, presets, MIDI."),
    ("Handbuch (EN)", "The full guide in English – same seven chapters."),
]

HANDBUCH_SCHRITTE = [
    ("Starten", "Portable EXE – kein Setup, kein Konto, kein Internet."),
    ("Optionen", "WAV und AIFF, One-Shot/Loop-Grenze in Sekunden."),
    ("Vorschau prüfen", "Dateiname, Zielordner, Genre, Samplelänge."),
    ("Zielordner", "Eigene Ordner, Genre und Subgenre – automatisch erkannt."),
]

FF = imageio_ffmpeg.get_ffmpeg_exe()


def ff(*args: str, probe: bool = False) -> str:
    lauf = subprocess.run(
        [FF, "-hide_banner", "-loglevel", "error", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if not probe and lauf.returncode != 0:
        raise RuntimeError(f"ffmpeg scheiterte:\n{' '.join(args)}\n{lauf.stderr[-3000:]}")
    return lauf.stderr


def dauer_von(pfad: Path) -> float:
    text = ff("-loglevel", "info", "-i", str(pfad), probe=True)
    treffer = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", text)
    if not treffer:
        return 0.0
    std, min_, sek = treffer.groups()
    return int(std) * 3600 + int(min_) * 60 + float(sek)


def schrift(pfad: str, groesse: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(pfad, groesse)
    except OSError:
        return ImageFont.truetype(SCHRIFT, groesse)


def verlauf() -> Image.Image:
    bild = Image.new("RGB", (B, H))
    zeichnen = ImageDraw.Draw(bild)
    for y in range(H):
        anteil = y / (H - 1)
        wert = int(18 + 12 * anteil)
        zeichnen.line([(0, y), (B, y)], fill=(wert, wert + 1, wert + 3))
    # Feines Korn gegen H.264-Streifen im dunklen Verlauf
    rauschen = Image.effect_noise((B, H), 3)
    korn = Image.merge("RGB", (rauschen, rauschen, rauschen))
    return ImageChops.add(bild, korn, 1.0, -128)


def umbrechen(text: str, font: ImageFont.FreeTypeFont, breite: int) -> list[str]:
    zeilen, aktuell = [], ""
    for wort in text.split():
        test = f"{aktuell} {wort}".strip()
        if font.getlength(test) <= breite:
            aktuell = test
        else:
            if aktuell:
                zeilen.append(aktuell)
            aktuell = wort
    if aktuell:
        zeilen.append(aktuell)
    return zeilen


def karte_titel() -> Image.Image:
    bild = verlauf().convert("RGBA")
    zeichnen = ImageDraw.Draw(bild)
    if LOGO and LOGO.exists():
        logo = Image.open(LOGO).convert("RGBA")
        logo.thumbnail((640, 300), Image.Resampling.LANCZOS)
        bild.alpha_composite(logo, ((B - logo.width) // 2, 176))

    titel = schrift(SCHRIFT_FETT, 100)
    unter = schrift(SCHRIFT, 46)
    klein = schrift(SCHRIFT, 34)

    def mittig(text: str, font, y: int, farbe) -> None:
        zeichnen.text(((B - font.getlength(text)) / 2, y), text, font=font, fill=farbe)

    mittig("Sample Organizer v1.0", titel, 508, WEISS)
    mittig("Samples analysieren, benennen, sortieren.", unter, 638, LEISE)
    mittig("In 2 Minuten erklärt · Windows · portabel · kostenlos", klein, 736, AKZENT)
    return bild


def karte_outro() -> Image.Image:
    bild = verlauf().convert("RGBA")
    zeichnen = ImageDraw.Draw(bild)
    titel = schrift(SCHRIFT_FETT, 84)
    unter = schrift(SCHRIFT, 44)
    url = schrift(SCHRIFT, 42)
    klein = schrift(SCHRIFT, 34)

    def mittig(text: str, font, y: int, farbe) -> None:
        zeichnen.text(((B - font.getlength(text)) / 2, y), text, font=font, fill=farbe)

    mittig("Jetzt ausprobieren", titel, 376, WEISS)
    mittig("Windows · portabel · kostenlos · 30 Sprachen", unter, 506, LEISE)
    zeichnen.line([(B // 2 - 140, 584), (B // 2 + 140, 584)], fill=AKZENT, width=4)
    mittig("github.com/Phitunednb/Sample-Organizer", url, 632, WEISS)
    mittig("Download: Releases → Sample_Organizer.exe", klein, 704, LEISE)
    mittig("Idee von PHITUNE · entwickelt mit FreeBuff", klein, 956, (126, 132, 144))
    return bild


def kapitel_overlay(nummer: int, anzahl: int, titel: str, text: str) -> Image.Image:
    bild = Image.new("RGBA", (B, H), (0, 0, 0, 0))
    zeichnen = ImageDraw.Draw(bild)

    oben = 742
    for y in range(oben, H):
        anteil = (y - oben) / (H - oben)
        zeichnen.line([(0, y), (B, y)], fill=(10, 11, 14, int(245 * min(1.0, anteil * 2.2))))

    marke = schrift(SCHRIFT_FETT, 26)
    zeichnen.text((96, 52), "SAMPLE ORGANIZER", font=marke, fill=(*AKZENT, 165))

    for i in range(anzahl):
        x = B - 96 - (anzahl - 1 - i) * 30
        farbe = (*AKZENT, 255) if i == nummer - 1 else (255, 255, 255, 70)
        zeichnen.ellipse([(x - 7, 56), (x + 7, 70)], fill=farbe)

    zeichnen.rectangle([(96, 836), (96 + 84, 841)], fill=(*AKZENT, 255))
    kopf = schrift(SCHRIFT_FETT, 54)
    zeichnen.text((96, 860), titel, font=kopf, fill=WEISS)

    fliesstext = schrift(SCHRIFT, 34)
    y = 940
    for zeile in umbrechen(text, fliesstext, B - 192)[:2]:
        zeichnen.text((96, y), zeile, font=fliesstext, fill=LEISE)
        y += 44
    return bild


def szene(bild: Path, overlay: Path | None, dauer: float, ziel: Path, temp: Path, karte: bool = False) -> Path:
    fade = min(0.35, dauer / 6)
    zwischen = temp / f"roh_{ziel.stem}.mp4"

    if karte:
        kette = f"fade=t=in:st=0:d={fade:.3f},fade=t=out:st={dauer - fade:.3f}:d={fade:.3f},format=yuv420p"
        ff("-y", "-loop", "1", "-t", f"{dauer:.3f}", "-i", str(bild),
           "-vf", kette, "-r", str(FPS),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-an", str(ziel))
        return ziel

    kette = (
        f"scale={BILD_BREITE}:{BILD_HOEHE}:force_original_aspect_ratio=decrease,"
        f"pad={B}:{H}:x=(ow-iw)/2:y={BILD_OBEN}+({BILD_HOEHE}-ih)/2:color={HINTERGRUND},"
        "format=yuv420p"
    )
    ff("-y", "-loop", "1", "-t", f"{dauer:.3f}", "-i", str(bild),
       "-vf", kette, "-r", str(FPS),
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
       "-an", str(zwischen))

    if overlay is None:
        zwischen.replace(ziel)
        return ziel

    ff("-y", "-i", str(zwischen), "-loop", "1", "-t", f"{dauer:.3f}", "-i", str(overlay),
       "-filter_complex",
       f"[0:v][1:v]overlay=0:0:format=auto,"
       f"fade=t=in:st=0:d={fade:.3f},fade=t=out:st={dauer - fade:.3f}:d={fade:.3f},format=yuv420p[v]",
       "-map", "[v]", "-t", f"{dauer:.3f}", "-r", str(FPS),
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
       "-movflags", "+faststart", "-an", str(ziel))
    zwischen.unlink(missing_ok=True)
    return ziel


def bilder_finden() -> list[Path]:
    if HANDBUCH_MODUS:
        return [p for p in HANDBUCH if p.exists()]
    if BILDQUELLE.is_dir():
        eigene = [
            p for p in sorted(BILDQUELLE.iterdir())
            if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
            and p.is_file() and not p.name.startswith(("_", "."))
        ]
        if eigene:
            return eigene[:8]
    return [p for p in HANDBUCH if p.exists()]


def srt_schreiben(abschnitte: list[tuple[str, float, float]]) -> None:
    def zeit(wert: float) -> str:
        std, rest = divmod(wert, 3600)
        min_, sek = divmod(rest, 60)
        return f"{int(std):02d}:{int(min_):02d}:{sek:06.3f}".replace(".", ",")

    zeilen: list[str] = []
    for nummer, (text, start, ende) in enumerate(abschnitte, start=1):
        zeilen += [str(nummer), f"{zeit(start)} --> {zeit(ende)}", text, ""]
    UNTERTITEL.write_text("\n".join(zeilen), encoding="utf-8")


def main() -> None:
    bilder = bilder_finden()
    if not bilder:
        raise SystemExit("Keine Bilder gefunden (video_images/ oder help_images/ fehlen).")

    schritte = HANDBUCH_SCHRITTE if HANDBUCH_MODUS else SCHRITTE
    schritt_dauer = (GESAMT_S - INTRO_S - OUTRO_S) / len(bilder)
    schritt_dauer = round(schritt_dauer * FPS) / FPS

    print(f"Bilder: {len(bilder)} → je {schritt_dauer:.2f} s, {INTRO_S} s Intro, {OUTRO_S} s Outro")
    print(f"Modus: {'Handbuchbilder' if HANDBUCH_MODUS else 'video_images/'} → {VIDEO.name}")
    for pfad in bilder:
        print("  -", pfad.name)

    temp = Path(tempfile.mkdtemp(prefix="so_video_"))
    teile: list[Path] = []
    abschnitte: list[tuple[str, float, float]] = []
    zeit = 0.0

    try:
        intro = temp / "intro.png"
        karte_titel().convert("RGB").save(intro)
        teile.append(szene(intro, None, INTRO_S, temp / "s00.mp4", temp, karte=True))
        abschnitte.append(("Sample Organizer v1.0 – Samples analysieren, benennen, sortieren.", zeit, zeit + INTRO_S))
        zeit += INTRO_S

        for nummer, pfad in enumerate(bilder, start=1):
            titel, text = schritte[nummer - 1] if nummer <= len(schritte) else (f"Schritt {nummer}", "")
            overlay = temp / f"ov_{nummer:02d}.png"
            kapitel_overlay(nummer, len(bilder), titel, text).save(overlay)
            teile.append(szene(pfad, overlay, schritt_dauer, temp / f"s{nummer:02d}.mp4", temp))
            abschnitte.append((f"{titel} – {text}", zeit, zeit + schritt_dauer))
            zeit += schritt_dauer
            print(f"  Szene {nummer}/{len(bilder)} fertig: {titel}")

        outro = temp / "outro.png"
        karte_outro().convert("RGB").save(outro)
        teile.append(szene(outro, None, OUTRO_S, temp / "s99.mp4", temp, karte=True))
        abschnitte.append(("Jetzt ausprobieren: github.com/Phitunednb/Sample-Organizer", zeit, zeit + OUTRO_S))

        liste = temp / "liste.txt"
        liste.write_text("".join(f"file '{teil.as_posix()}'\n" for teil in teile), encoding="utf-8")
        ff("-y", "-f", "concat", "-safe", "0", "-i", str(liste),
           "-c", "copy", "-movflags", "+faststart", str(VIDEO))
        srt_schreiben(abschnitte)
    finally:
        shutil.rmtree(temp, ignore_errors=True)

    print(f"\nVideo: {VIDEO} ({VIDEO.stat().st_size / 1_048_576:.1f} MB), Dauer {dauer_von(VIDEO):.2f} s")
    print(f"Untertitel: {UNTERTITEL} ({UNTERTITEL.stat().st_size} B)")


if __name__ == "__main__":
    main()
