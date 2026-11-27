# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Installations- und Update-Prüfung (Abschnitt 5 des Arbeitsdokuments).

Prüft beim Start: yabridge/yabridgectl vorhanden? Welche Version?
Update-Hinweis per GitHub-Releases (offline: still + Hinweis).
Der Ablauf bei Fehlen (erst fragen → Ordnerwahl mit Systemverzeichnis-
Hinweis → Installationsangebot mit Bestätigung) ist als Nachfrage-Kette
in der UI umgesetzt; diese Klasse liefert die Prüfergebnisse.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

#: Einziges offizielles Verweisziel (GitHub; yabridge.org ist Fake).
RELEASES_URL = "https://api.github.com/repos/robbert-vdh/yabridge/releases/latest"
#: Systemverzeichnisse, auf die der Home-Hinweis passt.
SYSTEM_VERZEICHNISSE = ("/usr", "/usr/local", "/opt")
#: Empfohlene benutzer-lokale Ablage (ohne Root, ohne Paketverwaltung).
EMPFOHLENE_ABLAGE = Path.home() / ".local" / "share" / "yabridge"


@dataclass
class PruefErgebnis:
    gefunden: bool
    version: Optional[str] = None
    pfad: Optional[str] = None
    update_verfuegbar: bool = False
    aktuellste_version: Optional[str] = None
    offline: bool = False
    im_systemverzeichnis: bool = False
    python_version: Optional[str] = None     # Laufzeit-Umgebung der GUI
    qt_version: Optional[str] = None         # Qt6/PyQt6 (nur Anzeige)
    aur_hinweis: str = ""       # AUR-Text für Arch


def python_version() -> str:
    """Version des interpretierenden Python 3 (Startprüfung, nur Anzeige)."""
    import sys
    return ".".join(str(x) for x in sys.version_info[:3])


def qt_version() -> Optional[str]:
    """Qt6-Version aus PyQt6 (liesgt nur, installiert/verwaltet nichts).

    Wine wird bewusst NICHT mehr geprüft (Festlegung 26.11.2026):
    Die Windows-/Wine-Seite ist Usersache; das GUI prüft nur seine
    eigene Laufzeit-Umgebung und yabridgectl selbst.
    """
    try:
        from PyQt6 import QtCore
        return QtCore.qVersion()
    except Exception:               # ImportError oder Qt-Initialisierungsfehler
        return None


def ist_systemverzeichnis(pfad: Path) -> bool:
    try:
        pfad_abs = pfad.resolve()
    except OSError:
        return False
    return any(str(pfad_abs).startswith(s) for s in SYSTEM_VERZEICHNISSE)


def aktuelle_release_version(timeout: float = 5.0) -> Optional[str]:
    """Liest die aktuelle GitHub-Release-Version; ohne Netz: None (still)."""
    try:
        with urllib.request.urlopen(RELEASES_URL, timeout=timeout) as antwort:
            daten = json.loads(antwort.read().decode("utf-8"))
            return daten.get("tag_name", "").lstrip("v") or None
    except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError):
        return None


def version_vergleichen(a: str, b: str) -> int:
    """-1/0/1 Versionsvergleich anhand der Zahlengruppen."""
    def tupel(v: str) -> list[int]:
        return [int(x) for x in re.findall(r"\d+", v)]
    ta, tb = tupel(a), tupel(b)
    laenge = max(len(ta), len(tb))
    ta += [0] * (laenge - len(ta))
    tb += [0] * (laenge - len(tb))
    return (ta > tb) - (ta < tb)


def pruefen(yabridgectl_pfad: str = "",
            update_pruefen: bool = True) -> PruefErgebnis:
    """Kombinierte Prüfung beim Programmstart."""
    from .yabridge import YabridgeCtl, STANDARD_INSTALL_DIR

    ergebnis = PruefErgebnis(gefunden=False)
    ergebnis.python_version = python_version()
    ergebnis.qt_version = qt_version()
    binary = YabridgeCtl.suche_binary()
    if yabridgectl_pfad:
        kandidat = Path(yabridgectl_pfad)
        binary = kandidat if kandidat.is_file() else binary
    if binary is None:
        if update_pruefen and aktuelle_release_version() is None:
            ergebnis.offline = True
        return ergebnis
    ctl = YabridgeCtl(binary=binary)
    ergebnis.gefunden = True
    ergebnis.pfad = str(binary)
    ergebnis.version = ctl.version()
    ergebnis.im_systemverzeichnis = ist_systemverzeichnis(Path(binary))
    if update_pruefen:
        aktuell = aktuelle_release_version()
        if aktuell is None:
            ergebnis.offline = True          # still + dezenter Hinweis
        elif ergebnis.version and version_vergleichen(ergebnis.version, aktuell) < 0:
            ergebnis.update_verfuegbar = True
            ergebnis.aktuellste_version = aktuell
    return ergebnis


def aur_hinweis(arch_linux: bool) -> str:
    """AUR-Hinweis (GUI stößt keine Paketverwaltung an)."""
    if arch_linux:
        return ("Auf Arch: yabridge-bin oder yabridge-git aus dem AUR – "
                "oder den universellen Download aus GitHub-Release nutzen.")
    return ""


def entpacke_release_archiv(archiv_pfad: Path, ziel: Path) -> Path:
    """Entpackt ein yabridge-Release-Archiv nach ziel.

    Das offizielle Archiv (z. B. yabridge-5.1.1.tar.gz) enthält selbst
    einen Ordner auf oberster Ebene ("yabridge/"). Würde man es direkt
    nach ~/.local/share/yabridge entpacken, entstünde dort verschachtelt
    ~/.local/share/yabridge/yabridge (Vorfall vom 24.11.2026). Deshalb:
    erst in ein Temp-Unterverzeichnis entpacken, dann den einzigen
    obersten Ordner strippen und die Inhalte direkt nach ziel schieben.

    Bestehende Dateien/Ordner im Ziel werden nie überschrieben.

    Rückgabe: ziel (mit yabridgectl usw. direkt darin), damit die
    Installation python-lokal bleibt (kein Root, keine Paketverwaltung).
    """
    import shutil
    import tarfile
    import tempfile

    ziel.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        entpackt = Path(tmp) / "entpackt"
        entpackt.mkdir()
        with tarfile.open(archiv_pfad) as tar:
            try:
                tar.extractall(entpackt, filter="data")
            except TypeError:               # Python < 3.12 hat kein filter=
                tar.extractall(entpackt)
        inhalte = list(entpackt.iterdir())
        oberste = [p for p in inhalte if p.is_dir()]
        if len(inhalte) == 1 and len(oberste) == 1:
            quelle_ordner = oberste[0]
        else:
            quelle_ordner = entpackt
        for eintrag in sorted(quelle_ordner.iterdir()):
            if (ziel / eintrag.name).exists():
                continue                   # nichts Bestehendes überschreiben
            shutil.move(str(eintrag), str(ziel / eintrag.name))
    return ziel
