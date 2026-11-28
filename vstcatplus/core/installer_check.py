# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Installation and update checks (section 5 of the working document).

Checks at startup: is yabridge/yabridgectl present? Which version?
Update-Hinweis per GitHub-Releases (offline: still + Hinweis).
The flow when missing (ask first, then folder pick with system-directory
hint, then install offer with confirmation) is implemented as a question
chain in the UI; this class provides the check results.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from .i18n import t
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

#: Only official reference target (GitHub; yabridge.org is fake).
RELEASES_URL = "https://api.github.com/repos/robbert-vdh/yabridge/releases/latest"
#: System directories the home hint applies to.
SYSTEM_VERZEICHNISSE = ("/usr", "/usr/local", "/opt")
#: Recommended user-local location (no root, no package manager).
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
    python_version: Optional[str] = None     # GUI runtime environment
    qt_version: Optional[str] = None         # Qt6/PyQt6 (display only)
    aur_hinweis: str = ""       # AUR hint text for Arch


def python_version() -> str:
    """Version of the interpreting Python 3 (startup check, display only)."""
    import sys
    return ".".join(str(x) for x in sys.version_info[:3])


def qt_version() -> Optional[str]:
    """Qt6 version from PyQt6 (read-only, installs/manages nothing).

    Wine is deliberately NOT checked anymore (decision 2026-11-26):
    the Windows/Wine side is the user's job; the GUI only checks its
    own runtime environment and yabridgectl itself.
    """
    try:
        from PyQt6 import QtCore
        return QtCore.qVersion()
    except Exception:               # ImportError or Qt initialization error
        return None


def ist_systemverzeichnis(pfad: Path) -> bool:
    try:
        pfad_abs = pfad.resolve()
    except OSError:
        return False
    return any(str(pfad_abs).startswith(s) for s in SYSTEM_VERZEICHNISSE)


def aktuelle_release_version(timeout: float = 5.0) -> Optional[str]:
    """Reads the current GitHub release version; offline: None (silent)."""
    try:
        with urllib.request.urlopen(RELEASES_URL, timeout=timeout) as antwort:
            daten = json.loads(antwort.read().decode("utf-8"))
            return daten.get("tag_name", "").lstrip("v") or None
    except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError):
        return None


def version_vergleichen(a: str, b: str) -> int:
    """-1/0/1 version comparison based on the number groups."""
    def tupel(v: str) -> list[int]:
        return [int(x) for x in re.findall(r"\d+", v)]
    ta, tb = tupel(a), tupel(b)
    laenge = max(len(ta), len(tb))
    ta += [0] * (laenge - len(ta))
    tb += [0] * (laenge - len(tb))
    return (ta > tb) - (ta < tb)


def pruefen(yabridgectl_pfad: str = "",
            update_pruefen: bool = True) -> PruefErgebnis:
    """Combined check at program start."""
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
            ergebnis.offline = True          # silent + subtle hint
        elif ergebnis.version and version_vergleichen(ergebnis.version, aktuell) < 0:
            ergebnis.update_verfuegbar = True
            ergebnis.aktuellste_version = aktuell
    return ergebnis


def aur_hinweis(arch_linux: bool) -> str:
    """AUR hint (the GUI never touches the package manager)."""
    if arch_linux:
        return t("On Arch: yabridge-bin or yabridge-git from the AUR "
                 "- or use the universal download from the GitHub release.")
    return ""


def entpacke_release_archiv(archiv_pfad: Path, ziel: Path) -> Path:
    """Extracts a yabridge release archive into ziel.

    The official archive (e.g. yabridge-5.1.1.tar.gz) itself contains
    a top-level folder ("yabridge/"). Extracting it directly
    into ~/.local/share/yabridge would nest
    ~/.local/share/yabridge/yabridge (incident of 2026-11-24). Hence:
    extract into a temp subfolder first, then strip the single
    top-level folder and move the contents directly into ziel.

    Existing files/folders in the target are never overwritten.

    Returns: ziel (with yabridgectl etc. directly inside) so the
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
                continue                   # never overwrite existing files
            shutil.move(str(eintrag), str(ziel / eintrag.name))
    return ziel
