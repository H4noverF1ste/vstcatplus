# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Wrapper around yabridgectl (pillar 1: management).

Deliberately thin: the GUI contains no audio or bridge logic,
it only calls the yabridgectl binary. All system boundaries from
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

from .i18n import t

#: Where yabridge is officially recommended in the user account.
STANDARD_INSTALL_DIR = Path.home() / ".local" / "share" / "yabridge"
#: Locations managed by yabridgectl sync (target view).
ZIEL_VERZEICHNISSE = {
    "VST2": Path.home() / ".vst" / "yabridge",
    "VST3": Path.home() / ".vst3" / "yabridge",
    "CLAP": Path.home() / ".clap" / "yabridge",
}


class YabridgeError(RuntimeError):
    """Error while calling yabridgectl."""


@dataclass
class AufrufErgebnis:
    ok: bool
    befehl: list[str]
    ausgabe: str = ""
    fehler: str = ""
    rueckgabe: int = 0


@dataclass
class PluginEintrag:
    """A (found) Windows plugin on the source side."""
    name: str
    pfad: Path
    format: str          # "VST2" | "VST3" | "CLAP" | "?"
    bits: str            # "64-Bit" | "32-Bit" | "?"

#: File extensions the format is detected by.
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
    """Very rough 32/64-bit detection on the PE header (no third-party code)."""
    try:
        if pfad.is_dir():
            # Konvention: Contents/x86_64-win/plugin.vst3 – manche Installer
            # (Soundpaint) name the file like the bundle itself;
            # hence: convention first, then any *.vst3 in the bundle.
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
                return "?"          # no parseable binary found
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
    """Scans a source directory for Windows plugin files/bundles.

    Special case: if the chosen source is itself a VST3 bundle (ending in
    .vst3) or a single plugin file, it is returned directly as the one
    match (then its interior must not be scanned,
    otherwise rglob would only find the plugin.vst3 inside the bundle).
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
        # source is the bundle itself -> exactly this one match
        return [PluginEintrag(quelle.name, quelle, "VST3",
                              bits_erkennen(quelle))]
    def _in_bundle_unterhalb(eintrag: Path) -> bool:
        # True if a .vst3 folder lies between this entry and the
        # chosen source (-> would double-count the bundle).
        for elternteil in eintrag.parents:
            if elternteil == quelle:
                return False
            if elternteil.name.lower().endswith(".vst3"):
                return True
        return False

    for eintrag in sorted(quelle.rglob("*")):
        if _in_bundle_unterhalb(eintrag):
            continue          # do not count VST3 bundle internals twice
        fmt = format_erkennen(eintrag)
        if fmt == "?":
            continue
        if fmt == "VST3":
            # Windows VST3s arrive as bundle folders OR as single
            # .vst3 file (Soundpaint & Co.) - both are allowed.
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
    """Reads the yabridge locations (read-only target view, right side).

    The user views links via `yabridgectl status`/file system;
    here we count the existing links without writing anything.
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
    """Thin invocation wrapper; never spawns processes other than yabridgectl."""

    def __init__(self, binary: Optional[str | Path] = None,
                 ask_callback=None):
        env = os.environ.get("YABRIDGECTL")
        self.binary = Path(binary or env or self.suche_binary() or "yabridgectl")
        # ask_callback(ok: bool) -> bool: prompt before every run (setting)
        self.ask_callback = ask_callback

    # -- locating --------------------------------------------------------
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

    # -- Execution -------------------------------------------------------
    def _laufen(self, argumente: list[str], ask_text: str = "") -> AufrufErgebnis:
        befehl = [str(self.binary), *argumente]
        if self.ask_callback and not self.ask_callback(" ".join(befehl)):
            return AufrufErgebnis(False, befehl, fehler="Vom Nutzer abgebrochen.",
                                  rueckgabe=125)
        try:
            aus = subprocess.run(befehl, capture_output=True, text=True,
                                timeout=300)
        except FileNotFoundError:
            raise YabridgeError(t("yabridgectl not found: {binary}")
                                .format(binary=self.binary))
        except subprocess.TimeoutExpired:
            raise YabridgeError(t("yabridgectl ran longer than 5 minutes."))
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
        """The automation button: add + sync in one (2-click goal)."""
        return [self.add(quelle), self.sync(prune=prune, verbose=verbose)]

    def status(self) -> AufrufErgebnis:
        return self._laufen(["status"])

    # -- Blacklist (offizielle yabridgectl-Subkommandos, verifiziert) -------
    def blacklist_add(self, pfad) -> AufrufErgebnis:
        """Exclude a file/directory from indexing (officially:
        'yabridgectl blacklist add <path>'). A BLACKLIST entry removes
        nothing and makes a subsequent 'sync' drop only THIS plugin link."""
        return self._laufen(["blacklist", "add", str(pfad)])

    def blacklist_rm(self, pfad) -> AufrufErgebnis:
        return self._laufen(["blacklist", "rm", str(pfad)])

    def blacklist_list(self) -> AufrufErgebnis:
        return self._laufen(["blacklist", "list"])


def _ist_relativ(pfad: Path, basis: Path) -> bool:
    try:
        return pfad.is_relative_to(basis)
    except AttributeError:                    # fallback for older Python versions
        try:
            pfad.relative_to(basis)
            return True
        except ValueError:
            return False


def quelle_warnungen(quelle: Path) -> list[str]:
    """Checks a source about to be registered for risky situations.

    Lesson from the recursion incident (2026-11-24): if ~/.vst, ~/.vst3 or
    ~/.clap (or a parent of the yabridge location) is registered
    as a source, yabridge links itself into itself on every sync
    (~/.vst3/yabridge/yabridge/...). Such sources may only be
    confirmed by the user after an explicit warning.
    """
    warnungen: list[str] = []
    quelle = quelle.resolve()
    ziel_pfade = [z.resolve() for z in ZIEL_VERZEICHNISSE.values()]
    if quelle == Path.home().resolve():
        warnungen.append(
            "The home directory was chosen as source. yabridge would "
            "search the ENTIRE home directory RECURSIVELY - this can slow "
            "the system down a lot and is best avoided altogether.")
    for ziel in ziel_pfade:
        try:
            if quelle == ziel or _ist_relativ(ziel, quelle):
                warnungen.append(
                    f"The source contains the yabridge location {ziel}. "
                    "On every sync yabridge would link the location into "
                    "itself (folder yabridge/yabridge/...). "
                    f"Recommendation: register only the Windows folder, "
                    f"e.g. {Path.home()}/.wine/drive_c/... - not "
                    "~/.vst or ~/.vst3.")
            elif _ist_relativ(quelle, ziel):
                warnungen.append(
                    f"The source is INSIDE the yabridge location {ziel}. "
                    "This is guaranteed to create recursion.")
        except (ValueError, OSError):
            pass
    return warnungen
