# Version: 0.7.1 (vergeben von Dirk Arnicke, 27.11.2026)
"""Tests für die Daten-Migration yabridge-gui -> vstcatplus."""
import tempfile
import unittest
from pathlib import Path

from vstcatplus.core import migration as migration_modul
from vstcatplus.core.migration import daten_migrieren


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.alt = self.tmp / "share" / "yabridge-gui"
        self.neu = self.tmp / "share" / "vstcatplus"
        self._alt_paare = migration_modul.MIGRATIONS_PAARE
        migration_modul.MIGRATIONS_PAARE = [(self.alt, self.neu)]

    def tearDown(self):
        migration_modul.MIGRATIONS_PAARE = self._alt_paare

    def test_verschiebt_bestehende_daten(self):
        self.alt.mkdir(parents=True)
        (self.alt / "katalog.json").write_text("{}")
        (self.alt / "plugin-bilder").mkdir()
        (self.alt / "plugin-bilder" / "x.png").write_bytes(b"\x89PNG")
        fertig = daten_migrieren()
        self.assertTrue(self.neu.is_dir())
        self.assertFalse(self.alt.exists())
        self.assertEqual((self.neu / "katalog.json").read_text(), "{}")
        self.assertTrue((self.neu / "plugin-bilder" / "x.png").is_file())
        self.assertEqual(len(fertig), 1)

    def test_ohne_alten_ordner_passiert_nichts(self):
        self.assertEqual(daten_migrieren(), [])
        self.assertFalse(self.neu.exists())

    def test_neuer_ordner_existiert_wird_nicht_ueberschrieben(self):
        self.alt.mkdir(parents=True)
        (self.alt / "katalog.json").write_text('{"alt": 1}')
        self.neu.mkdir(parents=True)
        (self.neu / "katalog.json").write_text('{"neu": 1}')
        daten_migrieren()
        self.assertIn('"neu"', (self.neu / "katalog.json").read_text())
        self.assertTrue(self.alt.exists())   # Alter bleibt liegen

    def test_idempotent(self):
        self.alt.mkdir(parents=True)
        daten_migrieren()
        self.assertEqual(daten_migrieren(), [])


if __name__ == "__main__":
    unittest.main()
