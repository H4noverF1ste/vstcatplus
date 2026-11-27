# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Tests für die Plugin-Bilder im Katalog (72×72, PNG/JPG).

Deckt ab: Maße-Lesen aus PNG- und JPG-Headern, Format- und
Größen-Prüfung, Kopieren in den eigenen Unterordner und die
Rundlauf-Persistenz des Bild-Dateinamens in der Katalog-Datendatei.
"""
import io
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from vstcatplus.core import catalog as catalog_modul
from vstcatplus.core.catalog import (
    BILD_MASSE, Katalog, KatalogEintrag, bild_masse, bild_pruefen,
)


def png_datei(pfad: Path, breite: int, hoehe: int) -> None:
    """Erzeugt eine echte (wenn auch einfarbige) PNG-Datei."""
    roh = b"\x00" + bytes([255, 0, 0, 255]) * breite   # 1 Zeile als Muster
    zeilen = roh * hoehe
    def chunk(marke: bytes, daten: bytes) -> bytes:
        return (struct.pack(">I", len(daten)) + marke + daten
                + struct.pack(">I", zlib.crc32(marke + daten) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", breite, hoehe, 8, 6, 0, 0, 0)
    inhalt = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
              + chunk(b"IDAT", zlib.compress(zeilen)) + chunk(b"IEND", b""))
    pfad.write_bytes(inhalt)


def jpg_datei(pfad: Path, breite: int, hoehe: int) -> None:
    """Erzeugt eine JPG-Datei mit SOF0-Header (Maße lesbar)."""
    sof = (b"\xFF\xC0\x00\x11\x08"
           + struct.pack(">HH", hoehe, breite)
           + b"\x03\x01\x11\x00\x02\x11\x01\x03\x11\x01")
    pfad.write_bytes(b"\xFF\xD8" + sof + b"\xFF\xD9")


class BildMasseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_png_masse(self):
        pfad = self.tmp / "bild.png"
        png_datei(pfad, 72, 72)
        self.assertEqual(bild_masse(pfad), (72, 72))

    def test_jpg_masse(self):
        pfad = self.tmp / "bild.jpg"
        jpg_datei(pfad, 72, 72)
        self.assertEqual(bild_masse(pfad), (72, 72))

    def test_unbekanntes_format(self):
        pfad = self.tmp / "bild.gif"
        pfad.write_bytes(b"GIF89a" + b"\x00" * 10)
        self.assertIsNone(bild_masse(pfad))


class BildPruefenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_korrekt_png(self):
        pfad = self.tmp / "ok.png"
        png_datei(pfad, *BILD_MASSE)
        self.assertIsNone(bild_pruefen(pfad))

    def test_falsche_groesse(self):
        pfad = self.tmp / "zu_gross.png"
        png_datei(pfad, 100, 50)
        fehler = bild_pruefen(pfad)
        self.assertIsNotNone(fehler)
        self.assertIn("100×50", fehler)
        self.assertIn("72×72", fehler)

    def test_falsches_format(self):
        pfad = self.tmp / "bild.webp"
        pfad.write_bytes(b"\x00" * 24)
        fehler = bild_pruefen(pfad)
        self.assertIsNotNone(fehler)
        self.assertIn("PNG und JPG", fehler)


class BildSetzenTest(unittest.TestCase):
    """bild_setzen: prüfen, kopieren, merken – Original bleibt unangetastet."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.datadatei = self.tmp / "katalog.json"
        self.katalog = Katalog(datadatei=self.datadatei)
        self.katalog.eintraege["Alpha#VST3#native"] = KatalogEintrag(
            schluessel="Alpha#VST3#native", name="Alpha", format="VST3",
            herkunft="native")
        # Eigenen Bild-Unterordner in den Temp-Bereich lenken
        self.bildordner = self.tmp / "plugin-bilder"
        self._alt = catalog_modul.BILD_VERZEICHNIS
        catalog_modul.BILD_VERZEICHNIS = self.bildordner

    def tearDown(self):
        catalog_modul.BILD_VERZEICHNIS = self._alt

    def test_kopieren_und_persistenz(self):
        quelle = self.tmp / "quellbild.png"
        png_datei(quelle, 72, 72)
        original = quelle.read_bytes()
        fehler = self.katalog.bild_setzen("Alpha#VST3#native", quelle)
        self.assertIsNone(fehler)
        # Kopie im eigenen Unterordner, Original unangetastet
        eintrag = self.katalog.eintraege["Alpha#VST3#native"]
        self.assertTrue(eintrag.bild.endswith(".png"))
        kopie = self.bildordner / eintrag.bild
        self.assertTrue(kopie.is_file())
        self.assertEqual(quelle.read_bytes(), original)
        self.assertEqual(kopie.read_bytes(), original)
        # Persistenz: neu laden bringt den Bild-Verweis zurück
        katalog2 = Katalog(datadatei=self.datadatei)
        self.assertEqual(katalog2.eintraege["Alpha#VST3#native"].bild,
                         eintrag.bild)

    def test_falsche_groesse_wird_nicht_kopiert(self):
        quelle = self.tmp / "falsch.png"
        png_datei(quelle, 64, 64)
        fehler = self.katalog.bild_setzen("Alpha#VST3#native", quelle)
        self.assertIsNotNone(fehler)
        self.assertEqual(self.katalog.eintraege["Alpha#VST3#native"].bild, "")
        self.assertFalse(self.bildordner.exists())

    def test_unbekanntes_plugin(self):
        quelle = self.tmp / "ok.jpg"
        jpg_datei(quelle, 72, 72)
        fehler = self.katalog.bild_setzen("Gibtsnicht#VST3#native", quelle)
        self.assertIsNotNone(fehler)


class ImportExportMitBildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.katalog = Katalog(datadatei=self.tmp / "katalog.json")
        self.katalog.eintraege["Alpha#VST3#native"] = KatalogEintrag(
            schluessel="Alpha#VST3#native", name="Alpha", format="VST3",
            herkunft="native", notiz="Pads", bild="Alpha-VST3-native.png")

    def test_export_enthaelt_bild(self):
        ziel = self.tmp / "export.json"
        self.katalog.exportieren(ziel)
        daten = json.loads(ziel.read_text())
        self.assertEqual(daten["Alpha#VST3#native"]["bild"],
                         "Alpha-VST3-native.png")


if __name__ == "__main__":
    unittest.main()
