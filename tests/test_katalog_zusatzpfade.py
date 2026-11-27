# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Tests für die Katalog-Zusatzpfade (Einstellungen → Katalogdaten).

Prüft die Kernlogik von native_scannen(zusatzpfade=...):
Formats-Erkennung je Fund, fehlende Pfade still, Deduplizierung
gegenüber den Standard-Suchpfaden.
"""
import tempfile
import unittest
from pathlib import Path

from vstcatplus.core.catalog import native_scannen
from vstcatplus.core.settings import Einstellungen


class ZusatzpfadScanTest(unittest.TestCase):
    def setUp(self):
        self.basis = Path(tempfile.mkdtemp())
        (self.basis / "EinPlugin.lv2").mkdir()
        (self.basis / "EinBundle.vst3").mkdir()
        (self.basis / "eins.so").touch()
        (self.basis / "zwei.clap").touch()
        (self.basis / "uninteressant.txt").touch()

    def test_formaterkennung_je_fund(self):
        befunde = {e.name: e.format
                   for e in native_scannen([self.basis])}
        self.assertEqual(befunde, {
            "EinPlugin.lv2": "LV2",
            "EinBundle.vst3": "VST3",
            "eins.so": "VST2",
            "zwei.clap": "CLAP",
        })   # .txt wird ignoriert

    def test_fehlender_pfad_still(self):
        # darf kein Fehler sein und nichts beitragen
        self.assertEqual(native_scannen([self.basis / "gibt_es_nicht"]), [])

    def test_doppelter_aufruf_ohne_duplikate(self):
        alle = native_scannen([self.basis, self.basis])
        schluessel = [e.schluessel for e in alle]
        self.assertEqual(len(schluessel), len(set(schluessel)))

    def test_ohne_argument_unveraendert(self):
        # Rückwärts-Kompatibilität: native_scannen() ohne Zusatzpfade
        ergebnis = native_scannen()
        self.assertIsInstance(ergebnis, list)
        for e in ergebnis:
            self.assertEqual(e.herkunft, "native")


class EinstellungenZusatzpfadeTest(unittest.TestCase):
    def test_feld_default_leer(self):
        e = Einstellungen()
        self.assertEqual(e.katalog_zusatzpfade, [])

    def test_rundlauf_ueber_json(self):
        import json
        e = Einstellungen()
        e.katalog_zusatzpfade = ["/srv/plugins", "/daten/lv2-sammlung"]
        import dataclasses
        daten = json.loads(json.dumps(
            {k: v for k, v in dataclasses.asdict(e).items() if k != "datei"}))
        geladen = Einstellungen()
        for schluessel, wert in daten.items():
            setattr(geladen, schluessel, wert)
        self.assertEqual(geladen.katalog_zusatzpfade,
                         ["/srv/plugins", "/daten/lv2-sammlung"])


if __name__ == "__main__":
    unittest.main()
