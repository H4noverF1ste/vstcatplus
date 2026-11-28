# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Security test after the airwindows incident (2026-11-24, Dirk's report):

Kernfrage: Kann irgendeine GUI-Aktion (add / rm / sync / blacklist /
disable) remove a single file outside the yabridge locations?

Der Mock modelliert Verlinkungen in einem isolierten Ziel-Ordner; native
plugin files live in separate "home" directories. The test
replays the complete workflow MULTIPLE times (three passes with
increasing operation density) and verifies after every step:
  - native files are present unchanged (content + count)
  - the target folder contains exactly the expected picture
  - no file outside of ZIEL was ever modified
"""
import os
import shutil
import stat
import tempfile
import unittest
from pathlib import Path

from vstcatplus.core import yabridge as yb
from vstcatplus.core.yabridge import YabridgeCtl

MOCK = Path(__file__).parent / "mock_yabridgectl"


class SicherheitsDurchlaeufeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ziel = self.tmp / "ablage"
        self.ziel.mkdir()
        # Native directories (NOT assumed under the yabridge locations)
        self.native_vst3 = self.tmp / "home" / ".vst3"            # direct, no /yabridge
        self.native_lv2 = self.tmp / "home" / ".lv2"
        for d, dateien in [(self.native_vst3, ["Airwindows_TapeTo8.vst3",
                                               "Airwindows_DistyDA.vst3"]),
                           (self.native_lv2, ["airwindows.lv2"])]:
            d.mkdir(parents=True)
            for name in dateien:
                (d / name).write_bytes(b"native-inhalt:" + name.encode())
        self.native_schatz = {str(p): p.read_bytes()
                              for d in (self.native_vst3, self.native_lv2)
                              for p in d.iterdir()}

        # Windows sources with two plugins
        self.quelle = self.tmp / "quelle"
        (self.quelle / "Plugins").mkdir(parents=True)
        (self.quelle / "Plugins" / "Alpha.dll").write_bytes(b"MZ-windows-vst2")
        (self.quelle / "Plugins" / "Soundpaint V.vst3").write_bytes(b"MZ-windows-vst3")

        umgebung = dict(os.environ)
        umgebung["YABRIDGE_MOCK_DATEN"] = str(self.tmp / "mockdaten")
        umgebung["YABRIDGE_MOCK_ZIEL"] = str(self.ziel)
        for k in ("YABRIDGE_MOCK_DATEN", "YABRIDGE_MOCK_ZIEL"):
            Path(umgebung[k]).mkdir(exist_ok=True) if k == "YABRIDGE_MOCK_DATEN" else None
        os.chmod(MOCK, os.stat(MOCK).st_mode | stat.S_IEXEC)
        self.ctl = YabridgeCtl(binary=MOCK)
        self.ctl._umgebung = umgebung

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _laufen(self, argumente):
        """Runs the mock with the test environment (like YabridgeCtl._laufen)."""
        import subprocess
        aus = subprocess.run([str(MOCK), *argumente], capture_output=True,
                             text=True, env=self.ctl._umgebung, timeout=30)
        return aus.returncode, aus.stdout + aus.stderr

    def _native_unversehrt(self):
        for pfad, inhalt in self.native_schatz.items():
            self.assertTrue(Path(pfad).exists(),
                            f"NATIVE DATEI VERLOREN: {pfad}")
            self.assertEqual(Path(pfad).read_bytes(), inhalt,
                             f"NATIVE FILE MODIFIED: {pfad}")

    def test_drei_durchlaeufe_workflow(self):
        """Pass 1: normal workflow; 2: with disabling; 3: with prune."""
        ziel_bild = self.ziel

        # --- Durchlauf 1: add + sync -------------------------------
        code, aus = self._laufen(["add", str(self.quelle / "Plugins")])
        self.assertEqual(code, 0, aus)
        code, aus = self._laufen(["sync"])
        self.assertEqual(code, 0, aus)
        verlinkt = sorted(p.name for p in ziel_bild.iterdir())
        self.assertEqual(verlinkt, ["Alpha.dll", "Soundpaint V.vst3"], aus)
        self._native_unversehrt()

        # --- Run 2: deactivating a plugin (blacklist + sync) ---
        pfad_alpha = str(self.quelle / "Plugins" / "Alpha.dll")
        code, aus = self._laufen(["blacklist", "add", pfad_alpha])
        self.assertEqual(code, 0, aus)
        code, aus = self._laufen(["sync"])
        self.assertEqual(code, 0, aus)
        verlinkt = sorted(p.name for p in ziel_bild.iterdir())
        # Alpha may be gone, Soundpaint MUST still be there:
        self.assertEqual(verlinkt, ["Soundpaint V.vst3"], aus)
        self._native_unversehrt()
        # Natives must never have been in the yabridge target:
        self.assertFalse((ziel_bild / "Airwindows_TapeTo8.vst3").exists())

        # --- Pass 3: rm + sync --prune (cleanup) -----------------------
        code, aus = self._laufen(["rm", str(self.quelle / "Plugins")])
        self.assertEqual(code, 0, aus)
        code, aus = self._laufen(["sync", "--prune"])
        self.assertEqual(code, 0, aus)
        # Sources are now unregistered => links orphaned => prune cleans up
        verlinkt = sorted(p.name for p in ziel_bild.iterdir())
        self.assertEqual(verlinkt, [], f"prune should have removed everything: {aus}")
        self._native_unversehrt()

    def test_blacklist_und_sync_greifen_nie_ausserhalb(self):
        """Blacklist entries keep a foreign file untouched."""
        fremd = self.tmp / "fremd" / "wichtig.txt"
        fremd.parent.mkdir(exist_ok=True)
        fremd.write_text("unantastbar")
        for schritt in ([ "add", str(self.quelle / "Plugins") ],
                        ["blacklist", "add", str(self.quelle / "Plugins" / "Alpha.dll")],
                        ["sync"],
                        ["sync", "--prune"],
                        ["blacklist", "list"],
                        ["rm", str(self.quelle / "Plugins")],
                        ["sync", "--prune"]):
            self._laufen(schritt)
            self._native_unversehrt()
            self.assertEqual(fremd.read_text(), "unantastbar")

    def test_sync_ohne_prune_laesst_verwaistes_stehen(self):
        """rm + sync WITHOUT prune: links stay until prune explicitly."""
        self._laufen(["add", str(self.quelle / "Plugins")])
        self._laufen(["sync"])
        self._laufen(["rm", str(self.quelle / "Plugins")])
        self._laufen(["sync"])
        verlinkt = sorted(p.name for p in self.ziel.iterdir())
        self.assertEqual(verlinkt, ["Alpha.dll", "Soundpaint V.vst3"],
                         "ohne --prune darf sync nichts entfernen")
        self._laufen(["sync", "--prune"])
        verlinkt = sorted(p.name for p in self.ziel.iterdir())
        self.assertEqual(verlinkt, [])


if __name__ == "__main__":
    unittest.main()


class RekursSchutzTest(unittest.TestCase):
    """After the yabridge/yabridge incident: risky source situations
    must be detected and displayed (Dirk's ls: 12-fold nested
    yabridge folder, because ~/.vst and ~/.vst3 were registered)."""

    def test_vst3_als_quelle_wird_gewarnt(self):
        
        from vstcatplus.core.yabridge import quelle_warnungen
        from pathlib import Path
        vst3 = Path.home() / ".vst3"
        warnungen = quelle_warnungen(vst3)
        self.assertTrue(any("yabridge location" in w for w in warnungen),
                        warnungen)

    def test_unproblematische_quelle_ohne_warnung(self):
        from vstcatplus.core.yabridge import quelle_warnungen
        from pathlib import Path
        quelle = Path.home() / ".wine" / "drive_c" / "Program Files" / "VST3"
        self.assertEqual(quelle_warnungen(quelle), [])

    def test_quelle_innerhalb_der_ablage_wird_gewarnt(self):
        from vstcatplus.core.yabridge import quelle_warnungen
        from pathlib import Path
        quelle = Path.home() / ".vst3" / "yabridge" / "yabridge"
        warnungen = quelle_warnungen(quelle)
        self.assertTrue(any("INSIDE" in w for w in warnungen), warnungen)

    def test_home_als_quelle_wird_gewarnt(self):
        from vstcatplus.core.yabridge import quelle_warnungen
        from pathlib import Path
        warnungen = quelle_warnungen(Path.home())
        self.assertTrue(any("home directory" in w for w in warnungen),
                        warnungen)


class KatalogNativeTrennungTest(unittest.TestCase):
    """The catalog must not treat the yabridge location in ~/.vst3 as
    'native' Plugins einsammeln."""

    def test_native_scan_ignoriert_yabridge_ablage(self):
        import tempfile
        from pathlib import Path
        from vstcatplus.core import yabridge as yb
        from vstcatplus.core import catalog
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            # ~/.vst3 with real location + real native plugin next to it
            (home / ".vst3" / "yabridge" / "Kontakt 7.vst3").mkdir(parents=True)
            (home / ".vst3" / "airwindows" / "TapeTo8.vst3").mkdir(parents=True)
            alt_ziel = dict(yb.ZIEL_VERZEICHNISSE)
            alt_native = list(catalog.NATIVE_SUCHPFADE["VST3"])
            try:
                yb.ZIEL_VERZEICHNISSE["VST3"] = home / ".vst3" / "yabridge"
                catalog.NATIVE_SUCHPFADE["VST3"] = [
                    home / ".vst3",           # contains the location -> critical
                    home / ".vst3" / "airwindows"]   # the native plugins
                treffer = catalog.native_scannen()
            finally:
                yb.ZIEL_VERZEICHNISSE.clear()
                yb.ZIEL_VERZEICHNISSE.update(alt_ziel)
                catalog.NATIVE_SUCHPFADE["VST3"] = alt_native
            namen = [e.name for e in treffer]
            self.assertIn("TapeTo8.vst3", [Path(n).name for n in namen],
                          "the real native plugin must be found")
            self.assertFalse(
                any("Kontakt" in n for n in namen),
                f"location content must not count as native: {namen}")
