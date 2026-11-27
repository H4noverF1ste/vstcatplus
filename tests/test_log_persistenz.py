# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Tests für das fortlaufende Log (Persistenz + Start-Pruefung)."""
import json
import tempfile
import unittest
from pathlib import Path

from vstcatplus.core.logbuch import (
    LogBuch, LogMeldung, MAX_DATEIGROESSE,
)


class FortlaufendesLogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.datei = self.tmp / "logbuch.json"

    def test_meldung_wird_sofort_gespeichert(self):
        log = LogBuch(datei=self.datei)
        log.ok("Testmeldung")
        daten = json.loads(self.datei.read_text(encoding="utf-8"))
        self.assertEqual(len(daten["eintraege"]), 1)
        self.assertEqual(daten["eintraege"][0]["text"], "Testmeldung")
        self.assertEqual(daten["eintraege"][0]["level"], "ok")

    def test_zeitstempel_mit_datum(self):
        # Seit 0.7.2.1: Datum UND Uhrzeit ( fortlaufendes Log )
        import re as _re
        log = LogBuch(datei=self.datei)
        log.ok("mit Datum")
        stempel = log.eintraege[0].zeitstempel
        self.assertRegex(
            stempel, _re.compile(r"^\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2}$"))

    def test_laden_ueber_sitzungen(self):
        log = LogBuch(datei=self.datei)
        log.info("alte Sitzung")
        # "Neustart": neues LogBuch laedt den alten Stand
        log2 = LogBuch(datei=self.datei)
        self.assertEqual(len(log2.eintraege), 1)
        self.assertEqual(log2.eintraege[0].text, "alte Sitzung")
        log2.ok("nach Neustart")
        log3 = LogBuch(datei=self.datei)
        self.assertEqual(len(log3.eintraege), 2)

    def test_eintragsgrenze_beim_laden_und_schreiben(self):
        log = LogBuch(max_eintraege=5, datei=self.datei)
        for i in range(8):
            log.info(f"Meldung {i}")
        self.assertEqual(len(log.eintraege), 5)
        log2 = LogBuch(max_eintraege=5, datei=self.datei)
        self.assertEqual(len(log2.eintraege), 5)
        self.assertEqual(log2.eintraege[0].text, "Meldung 3")

    def test_defekte_datei_laedt_leer(self):
        self.datei.parent.mkdir(parents=True, exist_ok=True)
        self.datei.write_text("{kein json", encoding="utf-8")
        log = LogBuch(datei=self.datei)
        self.assertEqual(log.eintraege, [])
        # und das Programm laeuft weiter:
        log.ok("trotzdem")

    def test_io_fehler_blockiert_nicht(self):
        # Pfad in einer (nicht existierenden) Datei als Verzeichnis
        boese = self.tmp / "blocker" / "logbuch.json"
        (self.tmp / "blocker").write_text("x", encoding="utf-8")
        log = LogBuch(datei=boese)
        log.ok("meldet trotzdem")     # kein Crash

    def test_start_pruefung_kleine_datei(self):
        log = LogBuch(datei=self.datei)
        log.info("klein")
        self.assertIsNone(LogBuch.start_pruefung(self.datei))
        # Datei unangetastet
        log2 = LogBuch(datei=self.datei)
        self.assertEqual(len(log2.eintraege), 1)

    def test_start_pruefung_grosse_datei_sichert_und_leert(self):
        log = LogBuch(datei=self.datei)
        # Datei kuenstlich ueber die Grenze bringen
        log.warnung("Fueller")
        self.datei.write_text(
            json.dumps({"eintraege": [
                {"zeitstempel": "12:00:00", "level": "info",
                 "text": "x" * 200, "roh": ""}
                for _ in range(MAX_DATEIGROESSE // 200 + 10)]}),
            encoding="utf-8")
        self.assertGreater(self.datei.stat().st_size, MAX_DATEIGROESSE)
        backup = LogBuch.start_pruefung(self.datei)
        self.assertIsNotNone(backup)
        self.assertTrue(backup.is_file())
        self.assertIn("logbuch-", backup.name)
        self.assertFalse(self.datei.exists())    # geleert
        # Neustart: Log leer, Backup lesbar
        log2 = LogBuch(datei=self.datei)
        self.assertEqual(log2.eintraege, [])
        gesichert = json.loads(backup.read_text(encoding="utf-8"))
        self.assertGreater(len(gesichert["eintraege"]), 0)

    def test_start_pruefung_ohne_datei(self):
        self.assertIsNone(LogBuch.start_pruefung(self.datei))


if __name__ == "__main__":
    unittest.main()
