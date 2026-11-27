# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Log-Ansicht: Klartext-Meldungen (Einfach) + Roh-Ausgabe (Fortgeschritten).

Reines Datenmodell, kein PyQt6-Import: Kernelogik ist ohne Qt testbar.
"""
from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

LEVEL_INFO = "info"
LEVEL_OK = "ok"
LEVEL_WARN = "warn"
LEVEL_ERR = "err"

#: Fortlaufendes Log (Dirks Wunsch 27.11.2026): Meldungen werden
#: sofort in die Datei geschrieben und beim Start wieder geladen –
#: das Log reicht damit über Sitzungen hinweg, auch nach Absturz.
STANDARD_DATEI = (Path.home() / ".local" / "share" / "vstcatplus"
                  / "logbuch.json")

#: Ueberschreitet die Log-Datei beim Programmstart diese Groesse
#: (1,5 MB), wird sie MIT ZEITSTEMPEL gesichert und geleert
#: (Dirks Vorgabe: der Nutzer wird darauf hingewiesen).
MAX_DATEIGROESSE = int(1.5 * 1024 * 1024)


@dataclass
class LogMeldung:
    zeitstempel: str
    level: str
    text: str
    roh: str = ""       # vollständige yabridgectl-Zeile (Fortgeschritten)


class LogBuch:
    """Sammelt Meldungen und informiert Abonnenten (GUI hängt sich an)."""

    def __init__(self, max_eintraege: int = 5000,
                 datei: Optional[Path] = None):
        self.datei = datei if datei is not None else STANDARD_DATEI
        self.max_eintraege = max_eintraege
        self.eintraege: list[LogMeldung] = self._laden()
        self._abonnenten: list[Callable[[LogMeldung], None]] = []

    def _laden(self) -> list[LogMeldung]:
        """Laedt das fortlaufende Log; defekte Datei => leer."""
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
        """Schreibt das Log sofort fortlaufend weg (crash-sicher).
        Ein IO-Fehler darf das Programm NIE blockieren."""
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

        Ist die Log-Datei groesser als 1,5 MB, wird sie MIT
        ZEITSTEMPEL in eine Backup-Datei gesichert und geleert.
        Rueckgabe: Pfad der Sicherung (fuer den Nutzer-Hinweis)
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
        # reicht daher nicht mehr als Ordnung. Aeltere Eintraege
        # aus frueheren Versionen behalten ihren kurzen Stempel.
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
        """Meldet ein yabridgectl-Aufrufergebnis Klartext + Rohform."""
        roh = (f"$ {' '.join(ergebnis.befehl)}\n"
               f"{ergebnis.ausgabe}\n{ergebnis.fehler}".strip())
        if ergebnis.rueckgabe == 125:
            self.warnung("Vom Nutzer abgebrochen.", roh)
        elif ergebnis.ok:
            self.ok("yabridgectl erfolgreich: " +
                    (ergebnis.ausgabe.splitlines()[-1]
                     if ergebnis.ausgabe else " ".join(ergebnis.befehl[1:]) or "ok"), roh)
        else:
            self.fehler("yabridgectl meldete einen Fehler (Rückgabe "
                        f"{ergebnis.rueckgabe}).", roh)

    # -- Filter/Suche (Fortgeschritten-Ansicht) --------------------------
    def gefiltert(self, suche: str = "", level: str = "alle",
                  quelle: str = "alle") -> list[LogMeldung]:
        suche = suche.lower().strip()
        treffer = []
        for m in self.eintraege:
            if level != "alle" and m.level != level:
                continue
            if quelle != "alle":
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
