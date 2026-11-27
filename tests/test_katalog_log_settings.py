# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Tests für Katalog (Säule 2) und Log-Buch."""
import json
import tempfile
import unittest
from pathlib import Path

from vstcatplus.core.catalog import Katalog, KatalogEintrag, native_scannen
from vstcatplus.core.logbuch import LogBuch
from vstcatplus.core.settings import Einstellungen


class KatalogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datadatei = Path(self.tmp.name) / "katalog.json"
        self.katalog = Katalog(datadatei=self.datadatei)

    def tearDown(self):
        self.tmp.cleanup()

    def test_leere_datendatei_laedt(self):
        self.assertFalse(self.katalog.eintraege)

    def test_notiz_und_tag_rundlauf(self):
        eintrag = KatalogEintrag(schluessel="Helm#LV2#native", name="Helm",
                                 format="LV2", herkunft="native")
        self.katalog.eintraege[eintrag.schluessel] = eintrag
        self.katalog.notiz_setzen(eintrag.schluessel, "für Bassflächen")
        self.katalog.tag_hinzufuegen(eintrag.schluessel, "#Synth")
        # neu laden (Persistenz!)
        katalog2 = Katalog(datadatei=self.datadatei)
        e = katalog2.eintraege[eintrag.schluessel]
        self.assertEqual(e.notiz, "für Bassflächen")
        self.assertEqual(e.tags, ["Synth"])     # '#' wird abgeschnitten

    def test_tag_duplikate_vermeiden(self):
        eintrag = KatalogEintrag(schluessel="X#VST3#native", name="X",
                                 format="VST3", herkunft="native")
        self.katalog.eintraege[eintrag.schluessel] = eintrag
        self.katalog.tag_hinzufuegen(eintrag.schluessel, "Synth")
        self.katalog.tag_hinzufuegen(eintrag.schluessel, "Synth")
        self.assertEqual(eintrag.tags, ["Synth"])
        self.katalog.tag_entfernen(eintrag.schluessel, "Synth")
        self.assertEqual(eintrag.tags, [])

    def test_suche_und_filter(self):
        daten = [
            KatalogEintrag("a#VST2#gebridgt (Wine)", "Alpha", "VST2",
                           "gebridgt (Wine)", tags=["Synth"], notiz="Pads"),
            KatalogEintrag("b#LV2#native", "Helm", "LV2", "native",
                           tags=["Synth", "Bass"]),
            KatalogEintrag("c#VST3#native", "Surge XT", "VST3", "native",
                           tags=["OpenSource"]),
        ]
        self.katalog.eintraege = {e.schluessel: e for e in daten}
        self.assertEqual(len(self.katalog.suchen(format_="LV2")), 1)
        self.assertEqual(len(self.katalog.suchen(herkunft="native")), 2)
        self.assertEqual(len(self.katalog.suchen(tag="Synth")), 2)
        treffer = self.katalog.suchen(text="pads")     # Notiz wird durchsucht
        self.assertEqual([e.name for e in treffer], ["Alpha"])
        self.assertEqual([e.name for e in self.katalog.suchen(text="surge")],
                         ["Surge XT"])

    def test_export_import(self):
        eintrag = KatalogEintrag("a#VST2#gebridgt (Wine)", "Alpha", "VST2",
                                 "gebridgt (Wine)", tags=["Synth"],
                                 notiz="Pads")
        self.katalog.eintraege = {eintrag.schluessel: eintrag}
        export = Path(self.tmp.name) / "export.json"
        self.katalog.exportieren(export)
        daten = json.loads(export.read_text(encoding="utf-8"))
        self.assertEqual(daten["a#VST2#gebridgt (Wine)"]["notiz"], "Pads")
        self.katalog.importieren(export)
        self.assertEqual(self.katalog.eintraege[eintrag.schluessel].notiz,
                         "Pads")

    def test_aktualisieren_bewahrt_notizen_verschwundener_plugins(self):
        eintrag = KatalogEintrag("alt#VST2#gebridgt (Wine)", "alt", "VST2",
                                 "gebridgt (Wine)", notiz="wichtig")
        self.katalog.eintraege = {eintrag.schluessel: eintrag}
        self.katalog.aktualisieren()
        self.assertTrue(eintrag.deaktiviert)
        self.assertEqual(eintrag.notiz, "wichtig")


class LogBuchTest(unittest.TestCase):
    def setUp(self):
        # Isolierte Log-Datei je Test: Das Log ist seit 0.7.2
        # fortlaufend (laedt + schreibt STANDARD_DATEI) – Tests
        # duerfen niemals die echte Datei anfassen.
        self.tmp = tempfile.TemporaryDirectory()
        import pathlib
        self.datei = pathlib.Path(self.tmp.name) / "logbuch.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_level_und_filter(self):
        log = LogBuch(datei=self.datei)
        log.info("gestartet")
        log.ok("Alpha synchronisiert", roh="$ yabridgectl sync")
        log.fehler("Delta deaktiviert")
        self.assertEqual(len(log.eintraege), 3)
        self.assertEqual(len(log.gefiltert(level="ok")), 1)
        self.assertEqual(len(log.gefiltert(suche="delta")), 1)

    def test_abonnent_wird_gerufen(self):
        log = LogBuch(datei=self.datei)
        gesehen = []
        log.abonnieren(gesehen.append)
        log.ok("Test")
        self.assertEqual(len(gesehen), 1)

    def test_export(self):
        log = LogBuch(datei=self.datei)
        log.ok("Zeile 1")
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "log.txt"
        # (Export-Inhalt hier indirekt über Rückgabewert geprüft)
        self.assertEqual(log.exportieren("/tmp/testlog-export.txt"), 1)


class EinstellungenTest(unittest.TestCase):
    def test_rundlauf(self):
        with tempfile.TemporaryDirectory() as tmp:
            datei = Path(tmp) / "einstellungen.json"
            e = Einstellungen.laden(datei=datei)
            e.standard_modus = "fortgeschritten"
            e.nachfragen_vor_lauf = False
            e.speichern()
            e2 = Einstellungen.laden(datei=datei)
            self.assertEqual(e2.standard_modus, "fortgeschritten")
            self.assertFalse(e2.nachfragen_vor_lauf)


if __name__ == "__main__":
    unittest.main()
