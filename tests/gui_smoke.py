"""Fenster-Test: baut Haupt- und Handbuchfenster versteckt auf.

Aufruf aus dem Projektordner:  python tests/gui_smoke.py
Beide Fenster bleiben unsichtbar (withdraw) und werden sofort geschlossen.
Der Mausrad-Teil prueft die Schrittweite fuer macOS (delta 1 und 0.5) und
Windows (delta 120).
"""

import os
import sys
import threading
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sample_organizer as so

FEHLER = []


def pruefe(name: str, bedingung: bool, info: object = "") -> None:
    if bedingung:
        print("  OK    %-30s %s" % (name, info))
    else:
        FEHLER.append(name)
        print("  FEHL  %-30s %s" % (name, info))


def wache() -> None:
    print("  FEHL  Zeitlimit: Fenster reagiert nicht")
    os._exit(3)


def main() -> int:
    print("=== Sample Organizer - Fenstertest (Plattform: %s) ===" % sys.platform)
    dauerwache = threading.Timer(120, wache)
    dauerwache.daemon = True
    dauerwache.start()

    so.sprachen_laden()
    app = so.SampleOrganizer()
    app.withdraw()
    app.update()
    pruefe("Hauptfenster gebaut", bool(app.winfo_exists()) and app.title() != "")
    pruefe(
        "Titelleiste",
        app.title().startswith(so.PROGRAMM_NAME),
        repr(app.title()),
    )

    hk = so.HilfeFenster(app)
    hk.withdraw()
    hk.update()
    pruefe(
        "Handbuch gebaut",
        bool(hk.winfo_exists()) and hk.title() != "",
        repr(hk.title()),
    )
    pruefe("Mausrad-Bindung", bool(hk.bind("<MouseWheel>")))

    aufrufe = []
    canvas = hk._inhalt._parent_canvas

    def merke(schritte: int, einheit: str = "units") -> None:
        aufrufe.append((schritte, einheit))

    canvas.yview_scroll = merke

    def rad(delta: float) -> list:
        aufrufe.clear()
        hk._rad_ausserhalb(types.SimpleNamespace(widget=hk, delta=delta))
        return list(aufrufe)

    pruefe("Rad auf: delta 1", rad(1) == [(-1, "units")], rad(1))
    pruefe("Rad Trackpad: 0.5", rad(0.5) == [(-1, "units")], rad(0.5))
    pruefe("Rad ab: delta -1", rad(-1) == [(1, "units")], rad(-1))
    pruefe("Rad Windows: 120", rad(120) == [(-20, "units")], rad(120))
    pruefe("Rad ohne Delta", rad(0) == [], rad(0))

    hk.destroy()
    app.destroy()
    dauerwache.cancel()
    print("=== Ergebnis: %d Fehler ===" % len(FEHLER))
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
