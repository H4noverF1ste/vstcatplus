# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Internationalization: JSON language packs, PyQt6-free and testable.

The source language of the GUI is ENGLISH: all user-visible strings
in the code are written in English and wrapped in t("..."). Language
packs (vstcatplus/i18n/<lang>.json) map English -> target language.
Fallback chain: chosen language -> system language -> English.
"""
from __future__ import annotations

import json
import locale
from pathlib import Path
from typing import Optional

#: Where the language packs live (inside the package).
I18N_VERZEICHNIS = Path(__file__).resolve().parent.parent / "i18n"

#: Languages that must ship with a pack.
UNTERSTUETZT = ("de", "en", "fr", "es")

_pack: dict[str, str] = {}
_aktiv: str = "en"


def system_sprache() -> str:
    """Detects the desktop language ('de', 'en', ...), robustly."""
    try:
        name = locale.getdefaultlocale()[0] or ""
    except ValueError:                 # broken LC_* values
        name = ""
    code = name.split("_")[0].lower()
    return code if code in UNTERSTUETZT else "en"


def sprache_aufloesen(wahl: str) -> str:
    """Resolves the setting: 'system' -> desktop language, else the
    choice itself. Unknown values fall back to English."""
    if wahl == "system":
        return system_sprache()
    return wahl if wahl in UNTERSTUETZT else "en"


def initialisieren(sprache: str) -> None:
    """Loads the pack for the language; missing pack => English.

    The pack is loaded for EVERY active language, including 'en':
    en.json maps the German DATA values that stay in files/settings
    for compatibility ("einfach", "hell", "gebridgt (Wine)" ...) to
    their English display form. Unknown keys fall back unchanged."""
    global _pack, _aktiv
    _pack = {}
    _aktiv = sprache_aufloesen(sprache)
    datei = I18N_VERZEICHNIS / f"{_aktiv}.json"
    try:
        if datei.is_file():
            daten = json.loads(datei.read_text(encoding="utf-8"))
            if isinstance(daten, dict):
                _pack = {str(k): str(v) for k, v in daten.items()}
    except (OSError, ValueError):
        _pack = {}                            # broken pack => English


def t(text: str) -> str:
    """Translates an English source string; unknown => unchanged.
    A broken or missing pack never blocks the program."""
    return _pack.get(text, text)


def aktive_sprache() -> str:
    """The currently active language code (for tests and the UI)."""
    return _aktiv


def pack_geladen() -> bool:
    """Whether a non-empty pack is active (for tests)."""
    return bool(_pack)


def verfuegbare_sprachen() -> list[str]:
    """All shipped packs, 'en' (source) always included."""
    ergebnis = {"en"}
    if I18N_VERZEICHNIS.is_dir():
        for datei in I18N_VERZEICHNIS.glob("*.json"):
            if datei.stem in UNTERSTUETZT:
                ergebnis.add(datei.stem)
    return sorted(ergebnis)
