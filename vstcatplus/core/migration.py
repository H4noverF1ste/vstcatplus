# Version: 0.7.1 (vergeben von Dirk Arnicke, 27.11.2026)
"""Daten-Migration yabridge-gui -> vstcatplus (Umbenennung 27.11.2026).

Die GUI-eigenen Ablagen hießen bis 0.7.0.x "yabridge-gui". Seit der
Umbenennung des Programms zu vstCAT+ heißen sie "vstcatplus". Diese
Migration verschiebt bestehende Daten beim ersten Start von 0.7.1,
damit Katalog, Bilder und Einstellungen nicht verloren gehen:

  ~/.local/share/yabridge-gui  ->  ~/.local/share/vstcatplus
  ~/.config/yabridge-gui       ->  ~/.config/vstcatplus

Externe yabridge-Ablagen (~/.local/share/yabridge, .vst/yabridge …)
werden NICHT angefasst – sie gehören dem CLI-Tool, nicht uns.
"""
from __future__ import annotations

import shutil
from pathlib import Path

#: Paare (alter Ordner, neuer Ordner) – nur GUI-eigene Bereiche.
MIGRATIONS_PAARE = [
    (Path.home() / ".local" / "share" / "yabridge-gui",
     Path.home() / ".local" / "share" / "vstcatplus"),
    (Path.home() / ".config" / "yabridge-gui",
     Path.home() / ".config" / "vstcatplus"),
]


def daten_migrieren() -> list[str]:
    """Verschiebt alte Ablagen an die neuen Orte.

    Rückgabe: Liste der durchgeführten Verschiebungen (für den Log).
    Still und idempotent: fehlt der alte Ordner oder existiert der
    neue schon, passiert nichts.
    """
    fertig = []
    for alt, neu in MIGRATIONS_PAARE:
        try:
            if not alt.is_dir() or neu.exists():
                continue
            neu.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(alt), str(neu))
            fertig.append(f"{alt} -> {neu}")
        except OSError:
            continue          # niemals den Start wegen Migration blockieren
    return fertig
