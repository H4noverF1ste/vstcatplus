# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Tests für den yabridgectl-Wrapper gegen den Mock (kein PyQt6 nötig)."""
import os
import stat
import tempfile
import unittest
from pathlib import Path

from vstcatplus.core.yabridge import (
    YabridgeCtl, YabridgeError, bits_erkennen, format_erkennen,
    quelle_scannen,
)

MOCK = Path(__file__).parent / "mock_yabridgectl"


class YabridgeWrapperTest(unittest.TestCase):
    def setUp(self):
        # Binary-Pfad auf den Mock zwingen (Umgebungseinstellung).
        self.ctl = YabridgeCtl(binary=MOCK)
        os.chmod(MOCK, os.stat(MOCK).st_mode | stat.S_IEXEC)

    def test_mock_wird_gefunden(self):
        self.assertTrue(self.ctl.gefunden)

    def test_version_parsen(self):
        self.assertEqual(self.ctl.version(), "5.1.1")

    def test_add(self):
        ergebnis = self.ctl.add(Path("/tmp/quelle"))
        self.assertTrue(ergebnis.ok)
        self.assertIn("Registered", ergebnis.ausgabe)

    def test_rm(self):
        self.assertTrue(self.ctl.rm(Path("/tmp/quelle")).ok)

    def test_sync_mit_optionen(self):
        ergebnis = self.ctl.sync(prune=True, verbose=True)
        self.assertTrue(ergebnis.ok)
        self.assertIn("--prune --verbose", " ".join(ergebnis.befehl))
        self.assertTrue(ergebnis.ok, ergebnis.fehler)

    def test_automatik_add_plus_sync(self):
        schritte = self.ctl.einbinden_und_synchronisieren(
            Path("/tmp/quelle"), prune=True)
        self.assertEqual(len(schritte), 2)
        self.assertTrue(all(s.ok for s in schritte))
        self.assertEqual(schritte[0].befehl[1], "add")
        self.assertEqual(schritte[1].befehl[1], "sync")

    def test_nachfrage_blockiert_lauf(self):
        self.ctl.ask_callback = lambda text: False
        ergebnis = self.ctl.add(Path("/tmp/quelle"))
        self.assertFalse(ergebnis.ok)
        self.assertEqual(ergebnis.rueckgabe, 125)

    def test_unbekanntes_kommando_ist_fehler(self):
        ergebnis = self.ctl._laufen(["unsinn"])
        self.assertFalse(ergebnis.ok)

    def test_nicht_gefunden_wirft_fehler(self):
        ctl = YabridgeCtl(binary="/gibt/es/nicht")
        with self.assertRaises(YabridgeError):
            ctl.add(Path("/tmp/quelle"))


class ScanTest(unittest.TestCase):
    def test_format_erkennen(self):
        self.assertEqual(format_erkennen(Path("Alpha.dll")), "VST2")
        self.assertEqual(format_erkennen(Path("Bravo.vst3")), "VST3")
        self.assertEqual(format_erkennen(Path("Charlie.clap-win")), "CLAP")
        self.assertEqual(format_erkennen(Path("liesmich.txt")), "?")

    def test_quelle_scannen(self):
        with tempfile.TemporaryDirectory() as basis:
            basis = Path(basis)
            (basis / "Alpha.dll").write_bytes(b"\x00" * 64)
            (basis / "Bravo.vst3").mkdir()
            (basis / "liesmich.txt").write_text("x")
            # Einzelne .vst3-Datei (wie Soundpaint) muss erkannt werden
            (basis / "Soundpaint V.vst3").write_bytes(b"MZ\x00" * 8)
            eintraege = quelle_scannen(basis)
            namen = sorted(e.name for e in eintraege)
            self.assertEqual(namen,
                             ["Alpha.dll", "Bravo.vst3", "Soundpaint V.vst3"])
            self.assertEqual(
                {e.name: e.format for e in eintraege if e.name ==
                 "Soundpaint V.vst3"}, {"Soundpaint V.vst3": "VST3"})
            formate = {e.name: e.format for e in eintraege}
            self.assertEqual(formate["Alpha.dll"], "VST2")
            self.assertEqual(formate["Bravo.vst3"], "VST3")

    def test_bits_erkennen_ohne_datei(self):
        self.assertEqual(bits_erkennen(Path("/gibt/es/nicht.dll")), "?")


class QuellSonderfaelleTest(unittest.TestCase):
    def test_quelle_ist_vst3_bundle(self):
        # Der Nutzer wählt das Bundle selbst als Quelle an
        with tempfile.TemporaryDirectory() as basis:
            bundle = Path(basis) / "Soundpaint V.vst3"
            (bundle / "Contents" / "x86_64-win").mkdir(parents=True)
            eintraege = quelle_scannen(bundle)
            self.assertEqual(len(eintraege), 1)
            self.assertEqual(eintraege[0].format, "VST3")
            self.assertEqual(eintraege[0].name, "Soundpaint V.vst3")


    def test_soundpaint_layout(self):
        # Dirks echter Fall: Bundle mit nicht-konformer Innen-Datei
        # .../VST3/Soundpaint V.vst3/Contents/x86_64-win/Soundpaint V.vst3
        pe = bytearray(128)
        pe[0:2] = b"MZ"
        pe[0x3C:0x40] = (0x40).to_bytes(4, "little")
        pe[0x40:0x44] = b"PE\x00\x00"
        pe[0x44:0x46] = (0x8664).to_bytes(2, "little")
        with tempfile.TemporaryDirectory() as basis:
            vst3_root = Path(basis) / "VST3"
            innen = vst3_root / "Soundpaint V.vst3" / "Contents" / "x86_64-win"
            innen.mkdir(parents=True)
            (innen / "Soundpaint V.vst3").write_bytes(bytes(pe))
            # 1) Quelle = VST3-Ordner darüber
            treffer = quelle_scannen(vst3_root)
            self.assertEqual([e.name for e in treffer], ["Soundpaint V.vst3"])
            self.assertEqual(treffer[0].format, "VST3")
            self.assertEqual(treffer[0].bits, "64-Bit")
            # 2) Quelle = das Bundle selbst
            treffer = quelle_scannen(vst3_root / "Soundpaint V.vst3")
            self.assertEqual(len(treffer), 1)
            self.assertEqual(treffer[0].bits, "64-Bit")
            # 3) Quelle = der x86_64-win-Ordner (Einzeldatei)
            treffer = quelle_scannen(innen)
            self.assertEqual([e.format for e in treffer], ["VST3"])

    def test_quelle_ist_einzelne_plugin_datei(self):
        with tempfile.TemporaryDirectory() as basis:
            datei = Path(basis) / "Solo.dll"
            datei.write_bytes(b"MZ" + b"\x00" * 62)
            eintraege = quelle_scannen(datei)
            self.assertEqual(len(eintraege), 1)
            self.assertEqual(eintraege[0].format, "VST2")


if __name__ == "__main__":
    unittest.main()
