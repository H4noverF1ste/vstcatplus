# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""GUI settings (own JSON in the user account, no system access)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path

STANDARD_DATEI = (Path.home() / ".config" / "vstcatplus"
                  / "einstellungen.json")

THEMEN = ("hell", "dunkel", "wie im System")
MODI = ("einfach", "fortgeschritten")


@dataclass
class Einstellungen:
    aussehen: str = "dunkel"            # theme: light/dark/system
    sprache: str = "system"             # language: system/de/en
    standard_modus: str = "einfach"      # mode at startup
    nachfragen_vor_lauf: bool = True    # confirm before every yabridgectl run
    update_hinweis: bool = True         # only with an internet connection
    yabridgectl_pfad: str = ""           # empty = auto (PATH / ~/.local/share/yabridge)
    katalog_datadatei: str = ""           # empty = default in user account
    katalog_zusatzpfade: list[str] = field(default_factory=list)
    datei: Path = field(default_factory=lambda: STANDARD_DATEI)

    @classmethod
    def laden(cls, datei: Path | None = None) -> "Einstellungen":
        datei = Path(datei or STANDARD_DATEI)
        e = cls(datei=datei)
        if datei.is_file():
            try:
                daten = json.loads(datei.read_text(encoding="utf-8"))
                for schluessel, wert in daten.items():
                    if hasattr(e, schluessel):
                        setattr(e, schluessel, wert)
            except (OSError, json.JSONDecodeError):
                pass
        e.datei = datei
        return e

    def speichern(self) -> None:
        self.datei.parent.mkdir(parents=True, exist_ok=True)
        daten = asdict(self)
        daten.pop("datei", None)
        self.datei.write_text(
            json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")
