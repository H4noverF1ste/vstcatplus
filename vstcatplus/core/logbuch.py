# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Log view: plain-text messages (Simple) + raw output (Advanced).

Pure data model, no PyQt6 import: core logic testable without Qt.
"""
from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .i18n import t

LEVEL_INFO = "info"
LEVEL_OK = "ok"
LEVEL_WARN = "warn"
LEVEL_ERR = "err"

#: Continuous log (Dirk's request 2026-11-27): messages are
#: immediately written to the file and reloaded at startup,
#: so the log spans sessions, even after a crash.
STANDARD_DATEI = (Path.home() / ".local" / "share" / "vstcatplus"
                  / "logbuch.json")

#: If the log file exceeds this size at program start
#: (1.5 MB), it is backed up WITH TIMESTAMP and emptied
#: (Dirk's rule: the user is informed about it).
MAX_DATEIGROESSE = int(1.5 * 1024 * 1024)


@dataclass
class LogMeldung:
    zeitstempel: str
    level: str
    text: str
    roh: str = ""       # full yabridgectl line (Advanced mode)


class LogBuch:
    """Collects messages and informs subscribers (the GUI hooks in)."""

    def __init__(self, max_eintraege: int = 5000,
                 datei: Optional[Path] = None):
        self.datei = datei if datei is not None else STANDARD_DATEI
        self.max_eintraege = max_eintraege
        self.eintraege: list[LogMeldung] = self._laden()
        self._abonnenten: list[Callable[[LogMeldung], None]] = []

    def _laden(self) -> list[LogMeldung]:
        """Loads the continuous log; broken file => empty."""
        try:
            if not self.datei.is_file():
                return []
            daten = json.loads(self.datei.read_text(encoding="utf-8"))
            eintraege = [
                LogMeldung(e["zeitstempel"], e["level"], e["text"],
                           e.get("roh", ""))
                for e in daten.get("eintraege", [])]
            return eintraege[-self.max_eintraege:]
        except (OSError, ValueError, KeyError, TypeError):
            return []

    def _speichern(self) -> None:
        """Writes the log immediately, continuously (crash-safe).
        An IO error must NEVER block the program."""
        try:
            self.datei.parent.mkdir(parents=True, exist_ok=True)
            daten = {"eintraege": [
                {"zeitstempel": m.zeitstempel, "level": m.level,
                 "text": m.text, "roh": m.roh}
                for m in self.eintraege]}
            self.datei.write_text(
                json.dumps(daten, ensure_ascii=False, indent=1),
                encoding="utf-8")
        except OSError:
            pass

    def abonnieren(self, funktion: Callable[[LogMeldung], None]) -> None:
        self._abonnenten.append(funktion)

    def start_pruefung(datei: Optional[Path] = None) -> Optional[Path]:
        """Programmstart-Pruefung (Dirks Vorgabe 27.11.2026):

        If the log file is larger than 1.5 MB, it is backed up
        WITH TIMESTAMP into a backup file and emptied.
        Returns: path of the backup (for the user notice)
        oder None, wenn nichts zu tun war / ein Fehler auftrat.
        """
        pfad = datei if datei is not None else STANDARD_DATEI
        try:
            if (not pfad.is_file()
                    or pfad.stat().st_size <= MAX_DATEIGROESSE):
                return None
            pfad.parent.mkdir(parents=True, exist_ok=True)
            stempel = time.strftime("%Y%m%d-%H%M%S")
            backup = pfad.parent / f"logbuch-{stempel}.json"
            nummer = 2
            while backup.exists():
                backup = pfad.parent / f"logbuch-{stempel}-{nummer}.json"
                nummer += 1
            shutil.move(str(pfad), str(backup))
            return backup
        except OSError:
            return None
    start_pruefung = staticmethod(start_pruefung)

    def _eintragen(self, level: str, text: str, roh: str) -> LogMeldung:
        # Datum + Zeit (Dirks Wunsch 27.11.2026, 0.7.2.1): Das
        # fortlaufende Log reicht ueber Sitzungen, Zeit allein
        # is no longer enough for ordering. Older entries
        # from earlier versions keep their short stamp.
        m = LogMeldung(zeitstempel=time.strftime("%d.%m.%Y %H:%M:%S"),
                       level=level, text=text, roh=roh)
        self.eintraege.append(m)
        if len(self.eintraege) > self.max_eintraege:
            self.eintraege = self.eintraege[-self.max_eintraege:]
        self._speichern()
        for abonnent in self._abonnenten:
            abonnent(m)
        return m

    def info(self, text: str, roh: str = "") -> None:
        self._eintragen(LEVEL_INFO, text, roh)

    def ok(self, text: str, roh: str = "") -> None:
        self._eintragen(LEVEL_OK, text, roh)

    def warnung(self, text: str, roh: str = "") -> None:
        self._eintragen(LEVEL_WARN, text, roh)

    def fehler(self, text: str, roh: str = "") -> None:
        self._eintragen(LEVEL_ERR, text, roh)

    def verarbeite_aufruf(self, ergebnis) -> None:
        """Logs a yabridgectl call result as plain text + raw form."""
        roh = (f"$ {' '.join(ergebnis.befehl)}\n"
               f"{ergebnis.ausgabe}\n{ergebnis.fehler}".strip())
        if ergebnis.rueckgabe == 125:
            self.warnung(t("Aborted by the user."), roh)
        elif ergebnis.ok:
            self.ok(t("yabridgectl successful: ") +
                    (ergebnis.ausgabe.splitlines()[-1]
                     if ergebnis.ausgabe else " ".join(ergebnis.befehl[1:]) or "ok"), roh)
        else:
            self.fehler(t("yabridgectl reported an error "
                          "(return code {code}).")
                        .format(code=ergebnis.rueckgabe), roh)

    # -- filter/search (Advanced view) -----------------------------------
    def gefiltert(self, suche: str = "", level: str = "all",
                  quelle: str = "all") -> list[LogMeldung]:
        suche = suche.lower().strip()
        treffer = []
        for m in self.eintraege:
            if level != "all" and m.level != level:
                continue
            if quelle != "all":
                inhalt = m.roh or m.text
                if quelle == "yabridgectl" and not inhalt.startswith("$") and "yabridgectl" not in inhalt:
                    continue
                if quelle == "gui" and inhalt.startswith("$"):
                    continue
            heuhaufen = f"{m.zeitstempel} {m.text} {m.roh}".lower()
            if suche and suche not in heuhaufen:
                continue
            treffer.append(m)
        return treffer

    def exportieren(self, pfad) -> int:
        zeilen = [f"{m.zeitstempel} [{m.level}] {m.text}"
                  + (f" | {m.roh}" if m.roh else "")
                  for m in self.eintraege]
        with open(pfad, "w", encoding="utf-8") as fh:
            fh.write("\n".join(zeilen))
        return len(zeilen)
