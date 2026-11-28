# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Tests for the JSON language pack system (core/i18n.py).

Covers: setting resolution, pack loading, t() fallback, broken pack
robustness, the shipped de/en packs and the German data values that
en.json maps for the English UI.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from vstcatplus.core import i18n
from vstcatplus.core.i18n import (
    UNTERSTUETZT, aktive_sprache, initialisieren, pack_geladen,
    sprache_aufloesen, t, verfuegbare_sprachen,
)


class SpracheAufloesenTest(unittest.TestCase):
    def test_bekannte_wahlen(self):
        self.assertEqual(sprache_aufloesen("de"), "de")
        self.assertEqual(sprache_aufloesen("en"), "en")

    def test_unbekannte_wahl_faellt_auf_englisch(self):
        self.assertEqual(sprache_aufloesen("xx"), "en")
        self.assertEqual(sprache_aufloesen(""), "en")

    def test_system_nutzt_desktop_sprache(self):
        with mock.patch.object(i18n, "system_sprache", return_value="de"):
            self.assertEqual(sprache_aufloesen("system"), "de")
        with mock.patch.object(i18n, "system_sprache", return_value="en"):
            self.assertEqual(sprache_aufloesen("system"), "en")

    def test_unterstuetzte_sprachen(self):
        self.assertEqual(UNTERSTUETZT, ("de", "en", "fr", "es"))


class PackLadenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.altes_verz = i18n.I18N_VERZEICHNIS
        i18n.I18N_VERZEICHNIS = Path(self.tmp.name)

    def tearDown(self):
        i18n.I18N_VERZEICHNIS = self.altes_verz
        initialisieren("en")
        self.tmp.cleanup()

    def _pack_schreiben(self, name, daten):
        (Path(self.tmp.name) / name).write_text(
            json.dumps(daten, ensure_ascii=False), encoding="utf-8")

    def test_pack_wird_geladen(self):
        self._pack_schreiben("de.json", {"Yes": "Ja", "No": "Nein"})
        initialisieren("de")
        self.assertTrue(pack_geladen())
        self.assertEqual(aktive_sprache(), "de")
        self.assertEqual(t("Yes"), "Ja")
        self.assertEqual(t("No"), "Nein")

    def test_unbekannter_string_bleibt_unveraendert(self):
        self._pack_schreiben("de.json", {"Yes": "Ja"})
        initialisieren("de")
        self.assertEqual(t("Completely unknown text"), "Completely unknown text")

    def test_fehlendes_pack_laeuft_auf_englisch_weiter(self):
        initialisieren("de")
        self.assertFalse(pack_geladen())
        self.assertEqual(aktive_sprache(), "de")
        self.assertEqual(t("Yes"), "Yes")

    def test_kaputtes_pack_blockiert_nie(self):
        (Path(self.tmp.name) / "de.json").write_text("{not json!",
                                                      encoding="utf-8")
        initialisieren("de")
        self.assertFalse(pack_geladen())
        self.assertEqual(t("Yes"), "Yes")

    def test_nicht_dict_pack_wird_ignoriert(self):
        self._pack_schreiben("de.json", ["a", "b"])
        initialisieren("de")
        self.assertFalse(pack_geladen())


class MitgeliefertePacksTest(unittest.TestCase):
    """The real packs in vstcatplus/i18n/ must work as shipped."""

    def test_verfuegbare_sprachen(self):
        sprachen = verfuegbare_sprachen()
        self.assertIn("de", sprachen)
        self.assertIn("en", sprachen)
        self.assertIn("fr", sprachen)
        self.assertIn("es", sprachen)

    def test_de_pack_roundtrip(self):
        initialisieren("de")
        self.assertEqual(aktive_sprache(), "de")
        self.assertEqual(t("Yes"), "Ja")
        self.assertEqual(t("No"), "Nein")
        # German data values display unchanged under de:
        self.assertEqual(t("einfach"), "einfach")

    def test_de_pack_uebersetzt_einen_langen_dialogtext(self):
        initialisieren("de")
        quelle = ("The log was larger than 1.5 MB.\n\n"
                  "It was backed up with timestamp to:\n{pfad}\n\n"
                  "The log now starts emptied.")
        erwartet = ("Das Logbuch war größer als 1,5 MB.\n\n"
                    "Es wurde mit Zeitstempel gesichert nach:\n{pfad}\n\n"
                    "Das Log startet jetzt geleert.")
        self.assertEqual(t(quelle), erwartet)

    def test_en_pack_abbildung_der_deutschen_datenwerte(self):
        initialisieren("en")
        self.assertEqual(aktive_sprache(), "en")
        self.assertEqual(t("einfach"), "Simple")
        self.assertEqual(t("fortgeschritten"), "Advanced")
        self.assertEqual(t("hell"), "Light")
        self.assertEqual(t("dunkel"), "Dark")
        self.assertEqual(t("wie im System"), "As in the system")
        self.assertEqual(t("gebridgt (Wine)"), "bridged (Wine)")
        # English source strings stay English:
        self.assertEqual(t("Yes"), "Yes")

    def test_fr_pack_kernStrings(self):
        initialisieren("fr")
        self.assertEqual(aktive_sprache(), "fr")
        self.assertEqual(t("Yes"), "Oui")
        self.assertEqual(t("No"), "Non")
        self.assertEqual(t("Settings"), "Param\u00e8tres")
        # German data values display in French:
        self.assertEqual(t("einfach"), "Simple")
        self.assertEqual(t("fortgeschritten"), "Avanc\u00e9")
        self.assertEqual(t("hell"), "Clair")
        self.assertEqual(t("dunkel"), "Fonc\u00e9")
        self.assertEqual(t("wie im System"), "Comme le syst\u00e8me")
        self.assertEqual(t("gebridgt (Wine)"), "bridg\u00e9 (Wine)")

    def test_es_pack_kernStrings(self):
        initialisieren("es")
        self.assertEqual(aktive_sprache(), "es")
        self.assertEqual(t("Yes"), "S\u00ed")
        self.assertEqual(t("Settings"), "Ajustes")
        self.assertEqual(t("einfach"), "Simple")
        self.assertEqual(t("fortgeschritten"), "Avanzado")
        self.assertEqual(t("hell"), "Claro")
        self.assertEqual(t("dunkel"), "Oscuro")
        self.assertEqual(t("wie im System"), "Seg\u00fan el sistema")
        self.assertEqual(t("gebridgt (Wine)"), "puenteado (Wine)")

    def test_fr_es_platzhalter_bleiben_intakt(self):
        for spr, vorwahl in (("fr", "Oui"), ("es", "S\u00ed")):
            initialisieren(spr)
            self.assertIn("{binary}", t("yabridgectl not found: {binary}"))
            self.assertIn(vorwahl, t("Yes"))

    def test_zuruecksetzen(self):
        initialisieren("en")


if __name__ == "__main__":
    unittest.main()
