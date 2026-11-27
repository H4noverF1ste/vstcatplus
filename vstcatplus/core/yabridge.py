# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Wrapper um yabridgectl (Säule 1: Verwaltung).

Bewusst dünn gehalten: Das GUI enthält keinerlei Audio- oder Bridge-Logik,
es ruft ausschließlich das yabridgectl-Binary auf. Alle Systemgrenzen aus
Abschnitt 8 des Arbeitsdokuments werden hier respektiert.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

#: Wo yabridge offiziell empfohlen im Benutzerkonto installiert wird.
STANDARD_INSTALL_DIR = Path.home() / ".local" / "share" / "yabridge"
#: Ablageorte, die yabridgectl sync verwaltet (Ziel-Ansicht).
ZIEL_VERZEICHNISSE = {
    "VST2": Path.home() / ".vst" / "yabridge",
    "VST3": Path.home() / ".vst3" / "yabridge",
    "CLAP": Path.home() / ".clap" / "yabridge",
}


class YabridgeError(RuntimeError):
    """Fehler beim Aufruf von yabridgectl."""


@dataclass
class AufrufErgebnis:
    ok: bool
    befehl: list[str]
    ausgabe: str = ""
    fehler: str = ""
    rueckgabe: int = 0


@dataclass
class PluginEintrag:
    """Ein (gefundenes) Windows-Plugin auf der Quell-Seite."""
    name: str
    pfad: Path
    format: str          # "VST2" | "VST3" | "CLAP" | "?"
    bits: str            # "64-Bit" | "32-Bit" | "?"

#: Dateiendungen, an denen das Format erkannt wird.
_FORMAT_NACH_ENDUNG = {
    ".dll": "VST2",
    ".vst3": "VST3",
    ".clap-win": "CLAP",
}


def format_erkennen(pfad: Path) -> str:
    name = pfad.name.lower()
    for endung, fmt in _FORMAT_NACH_ENDUNG.items():
        if name.endswith(endung):
            return fmt
    return "?"


def bits_erkennen(pfad: Path) -> str:
    """Sehr grobe 32/64-Bit-Erkennung am PE-Header (ohne Fremdcode)."""
    try:
        if pfad.is_dir():
            # Konvention: Contents/x86_64-win/plugin.vst3 – manche Installer
            # (Soundpaint) benennen die Datei aber wie das Bundle selbst;
            # darum: erst die Konvention, dann beliebige *.vst3 im Bundle.
            kandidaten = [pfad / "Contents" / "x86_64-win" / "plugin.vst3",
                          pfad / "Contents" / "x86-win" / "plugin.vst3"]
            treffer = next((k for k in kandidaten if k.is_file()), None)
            if treffer is None:
                for arch in ("x86_64-win", "x86-win", "arm64-win", "x86_64-linux", "i686-linux"):
                    unterordner = pfad / "Contents" / arch
                    if unterordner.is_dir():
                        treffer = next(iter(sorted(unterordner.glob("*.vst3"))), None)
                        if treffer:
                            break
            target = treffer or pfad
            if target.is_dir():
                return "?"          # keine auswertbare Binärdatei gefunden
        else:
            target = pfad
        with open(target, "rb") as fh:
            fh.seek(0x3C)
            pe_ofs = int.from_bytes(fh.read(4), "little")
            fh.seek(pe_ofs + 4)
            maschine = int.from_bytes(fh.read(2), "little")
        if maschine == 0x8664:
            return "64-Bit"
        if maschine == 0x14C:
            return "32-Bit"
    except OSError:
        pass
    return "?"


def quelle_scannen(quelle: Path) -> list[PluginEintrag]:
    """Scannt ein Quellverzeichnis nach Windows-Plugin-Dateien/-Bundles.

    Sonderfall: Ist die gewählte Quelle selbst ein VST3-Bundle (endet auf
    .vst3) oder eine einzelne Plugin-Datei, wird sie direkt als der eine
    Treffer zurückgegeben (dann darf ihr Inneres nicht gescannt werden,
    sonst fände der rglob nur die plugin.vst3 im Bundle-Inneren).
    """
    eintraege: list[PluginEintrag] = []
    if quelle.is_file():
        fmt = format_erkennen(quelle)
        if fmt != "?":
            return [PluginEintrag(quelle.name, quelle, fmt,
                                  bits_erkennen(quelle))]
        return eintraege
    if not quelle.is_dir():
        return eintraege
    if quelle.name.lower().endswith(".vst3"):
        # Quelle ist das Bundle selbst -> genau dieser eine Treffer
        return [PluginEintrag(quelle.name, quelle, "VST3",
                              bits_erkennen(quelle))]
    def _in_bundle_unterhalb(eintrag: Path) -> bool:
        # True, wenn ein .vst3-Ordner zwischen diesem Eintrag und der
        # gewählten Quelle liegt (-> wäre eine Doppelzählung des Bundles).
        for elternteil in eintrag.parents:
            if elternteil == quelle:
                return False
            if elternteil.name.lower().endswith(".vst3"):
                return True
        return False

    for eintrag in sorted(quelle.rglob("*")):
        if _in_bundle_unterhalb(eintrag):
            continue          # Innereien eines VST3-Bundles nicht doppelt zählen
        fmt = format_erkennen(eintrag)
        if fmt == "?":
            continue
        if fmt == "VST3":
            # Windows-VST3s kommen als Bundle-Ordner ODER als einzelne
            # .vst3-Datei vor (Soundpaint & Co.) – beides zulassen.
            pass
        elif fmt in ("VST2", "CLAP") and not eintrag.is_file():
            continue
        eintraege.append(
            PluginEintrag(
                name=eintrag.name,
                pfad=eintrag,
                format=fmt,
                bits=bits_erkennen(eintrag),
            )
        )
    return eintraege


def ziel_scannen() -> list[dict]:
    """Liest die yabridge-Ablagen (Nur-Lese-Ziel-Ansicht, rechts).

    Verlinkungen zeigt der Nutzer via `yabridgectl status`/Dateisystem;
    hier zählen wir die vorhandenen Verlinkungen, ohne etwas zu schreiben.
    """
    ergebnis: list[dict] = []
    for fmt, verzeichnis in ZIEL_VERZEICHNISSE.items():
        if not verzeichnis.is_dir():
            continue
        for kind in verzeichnis.iterdir():
            if kind.is_symlink() or kind.is_file() or kind.is_dir():
                ergebnis.append(
                    {"name": kind.name, "format": fmt,
                     "pfad": str(kind.resolve()),
                     "verlinkt": kind.is_symlink()}
                )
    return ergebnis


class YabridgeCtl:
    """Dünner Aufruf-Wrapper; erzeugt niemals Prozesse außer yabridgectl."""

    def __init__(self, binary: Optional[str | Path] = None,
                 ask_callback=None):
        env = os.environ.get("YABRIDGECTL")
        self.binary = Path(binary or env or self.suche_binary() or "yabridgectl")
        # ask_callback(ok: bool) -> bool: Nachfrage vor jedem Lauf (Einstellung)
        self.ask_callback = ask_callback

    # -- Auffinden -------------------------------------------------------
    @staticmethod
    def suche_binary() -> Optional[Path]:
        im_path = shutil.which("yabridgectl")
        if im_path:
            return Path(im_path)
        kandidat = STANDARD_INSTALL_DIR / "yabridgectl"
        if kandidat.is_file() and os.access(kandidat, os.X_OK):
            return kandidat
        return None

    @property
    def gefunden(self) -> bool:
        return self.binary.is_file() and os.access(self.binary, os.X_OK) \
            or shutil.which(str(self.binary)) is not None

    def version(self) -> Optional[str]:
        try:
            aus = subprocess.run([str(self.binary), "--version"],
                                 capture_output=True, text=True, timeout=10)
            treffer = re.search(r"(\d+\.\d+\.\d+)", aus.stdout)
            return treffer.group(1) if treffer else None
        except (OSError, subprocess.TimeoutExpired):
            return None

    # -- Ausführung ------------------------------------------------------
    def _laufen(self, argumente: list[str], ask_text: str = "") -> AufrufErgebnis:
        befehl = [str(self.binary), *argumente]
        if self.ask_callback and not self.ask_callback(" ".join(befehl)):
            return AufrufErgebnis(False, befehl, fehler="Vom Nutzer abgebrochen.",
                                  rueckgabe=125)
        try:
            aus = subprocess.run(befehl, capture_output=True, text=True,
                                timeout=300)
        except FileNotFoundError:
            raise YabridgeError(f"yabridgectl nicht gefunden: {self.binary}")
        except subprocess.TimeoutExpired:
            raise YabridgeError("yabridgectl lief länger als 5 Minuten.")
        ok = aus.returncode == 0
        return AufrufErgebnis(ok, befehl, aus.stdout.strip(),
                              aus.stderr.strip(), aus.returncode)

    # -- Kommandos (Einzelschritte + Automatik) --------------------------
    def add(self, quelle: Path) -> AufrufErgebnis:
        return self._laufen(["add", str(quelle)])

    def rm(self, quelle: Path) -> AufrufErgebnis:
        return self._laufen(["rm", str(quelle)])

    def sync(self, prune: bool = False, verbose: bool = False,
             force: bool = False, no_verify: bool = False) -> AufrufErgebnis:
        argumente = ["sync"]
        if prune:
            argumente.append("--prune")
        if verbose:
            argumente.append("--verbose")
        if force:
            argumente.append("--force")
        if no_verify:
            argumente.append("--no-verify")
        return self._laufen(argumente)

    def einbinden_und_synchronisieren(self, quelle: Path,
                                      prune: bool = False,
                                      verbose: bool = False) -> list[AufrufErgebnis]:
        """Der Automatik-Button: add + sync in einem (2-Klick-Ziel)."""
        return [self.add(quelle), self.sync(prune=prune, verbose=verbose)]

    def status(self) -> AufrufErgebnis:
        return self._laufen(["status"])

    # -- Blacklist (offizielle yabridgectl-Subkommandos, verifiziert) -------
    def blacklist_add(self, pfad) -> AufrufErgebnis:
        """Datei/Verzeichnis von der Indizierung ausnehmen (offiziell:
        'yabridgectl blacklist add <path>'). Ein BLACKLIST-Eintrag löscht
        nichts und lässt nachfolgendes 'sync' nur DIESEN Plugin-Link weg."""
        return self._laufen(["blacklist", "add", str(pfad)])

    def blacklist_rm(self, pfad) -> AufrufErgebnis:
        return self._laufen(["blacklist", "rm", str(pfad)])

    def blacklist_list(self) -> AufrufErgebnis:
        return self._laufen(["blacklist", "list"])


def _ist_relativ(pfad: Path, basis: Path) -> bool:
    try:
        return pfad.is_relative_to(basis)
    except AttributeError:                    # Fallback für ältere Python-Versionen
        try:
            pfad.relative_to(basis)
            return True
        except ValueError:
            return False


def quelle_warnungen(quelle: Path) -> list[str]:
    """Prüft eine zu registrierende Quelle auf gefährliche Lagen.

    Lehre aus dem Rekurs-Vorfall (24.11.2026): Wird ~/.vst, ~/.vst3 oder
    ~/.clap (oder ein Überordner der yabridge-Ablage) als Quelle
    registriert, verlinkt sich yabridge bei jedem Sync in sich selbst
    (~/.vst3/yabridge/yabridge/…). Solche Quellen dürfen nur nach
    ausdrücklichem Hinweis durch den Nutzer bestätigt werden.
    """
    warnungen: list[str] = []
    quelle = quelle.resolve()
    ziel_pfade = [z.resolve() for z in ZIEL_VERZEICHNISSE.values()]
    if quelle == Path.home().resolve():
        warnungen.append(
            "Das Home-Verzeichnis wurde als Quelle gewählt. "
            "yabridge würde REKURSIV das gesamte Home-Verzeichnis "
            "durchsuchen – das kann das System stark verlangsamen und "
            "lieber ganz vermieden werden.")
    for ziel in ziel_pfade:
        try:
            if quelle == ziel or _ist_relativ(ziel, quelle):
                warnungen.append(
                    f"Die Quelle enthält die yabridge-Ablage {ziel}. "
                    "yabridge würde bei jedem Sync die Ablage in sich "
                    "selbst neu verlinken (Ordner yabridge/yabridge/…). "
                    f"Empfehlung: nur den Windows-Ordner registrieren, "
                    f"z. B. {Path.home()}/.wine/drive_c/… – nicht "
                    "~/.vst bzw. ~/.vst3.")
            elif _ist_relativ(quelle, ziel):
                warnungen.append(
                    f"Die Quelle liegt INNERHALB der yabridge-Ablage "
                    f"{ziel}. Das erzeugt auf jeden Fall Rekursionen.")
        except (ValueError, OSError):
            pass
    return warnungen
