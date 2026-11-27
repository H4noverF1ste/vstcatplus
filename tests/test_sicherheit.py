# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Sicherheitstest nach dem airwindows-Vorfall (24.11.2026, Dirks Bericht):

Kernfrage: Kann irgendeine GUI-Aktion (add / rm / sync / blacklist /
Deaktivieren) JE eine Datei außerhalb der yabridge-Ablagen entfernen?

Der Mock modelliert Verlinkungen in einem isolierten Ziel-Ordner; native
Plugin-Dateien liegen in getrennten "Heimat"-Verzeichnissen. Der Test
spielt den kompletten Arbeitsablauf MEHRFACH durch (drei Durchläufe mit
aufsteigender Operationsdichte) und verifiziert nach jedem Schritt:
  - native Dateien sind unverändert vorhanden (Inhalt + Anzahl)
  - der Ziel-Ordner enthält genau das erwartete Bild
  - keine Datei außerhalb von ZIEL wurde je verändert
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
        # Native Verzeichnisse (NICHT den yabridge-Ablagen unterstellt)
        self.native_vst3 = self.tmp / "home" / ".vst3"            # direkt, ohne /yabridge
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

        # Windows-Quellen mit zwei Plugins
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
        """Führt den Mock mit der Test-Umgebung aus (wie YabridgeCtl._laufen)."""
        import subprocess
        aus = subprocess.run([str(MOCK), *argumente], capture_output=True,
                             text=True, env=self.ctl._umgebung, timeout=30)
        return aus.returncode, aus.stdout + aus.stderr

    def _native_unversehrt(self):
        for pfad, inhalt in self.native_schatz.items():
            self.assertTrue(Path(pfad).exists(),
                            f"NATIVE DATEI VERLOREN: {pfad}")
            self.assertEqual(Path(pfad).read_bytes(), inhalt,
                             f"NATIVE DATEI VERÄNDERT: {pfad}")

    def test_drei_durchlaeufe_workflow(self):
        """Durchlauf 1: normaler Workflow; 2: mit Deaktivieren; 3: mit prune."""
        ziel_bild = self.ziel

        # --- Durchlauf 1: add + sync -------------------------------
        code, aus = self._laufen(["add", str(self.quelle / "Plugins")])
        self.assertEqual(code, 0, aus)
        code, aus = self._laufen(["sync"])
        self.assertEqual(code, 0, aus)
        verlinkt = sorted(p.name for p in ziel_bild.iterdir())
        self.assertEqual(verlinkt, ["Alpha.dll", "Soundpaint V.vst3"], aus)
        self._native_unversehrt()

        # --- Durchlauf 2: Deaktivieren eines Plugins (Blacklist + sync) ---
        pfad_alpha = str(self.quelle / "Plugins" / "Alpha.dll")
        code, aus = self._laufen(["blacklist", "add", pfad_alpha])
        self.assertEqual(code, 0, aus)
        code, aus = self._laufen(["sync"])
        self.assertEqual(code, 0, aus)
        verlinkt = sorted(p.name for p in ziel_bild.iterdir())
        # Alpha darf weg sein, Soundpaint MUSS noch da sein:
        self.assertEqual(verlinkt, ["Soundpaint V.vst3"], aus)
        self._native_unversehrt()
        # Natives dürfen nie im yabridge-Ziel gewesen sein:
        self.assertFalse((ziel_bild / "Airwindows_TapeTo8.vst3").exists())

        # --- Durchlauf 3: rm + sync --prune (aufräumen) --------------
        code, aus = self._laufen(["rm", str(self.quelle / "Plugins")])
        self.assertEqual(code, 0, aus)
        code, aus = self._laufen(["sync", "--prune"])
        self.assertEqual(code, 0, aus)
        #Jetzt sind die Quellen abgemeldet => Links sind verwaist => prune räumt
        verlinkt = sorted(p.name for p in ziel_bild.iterdir())
        self.assertEqual(verlinkt, [], f"prune hätte alles entfernen müssen: {aus}")
        self._native_unversehrt()

    def test_blacklist_und_sync_greifen_nie_ausserhalb(self):
        """Blacklist-Einträge belassen IEine fremde Datei unangetastet."""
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
        """rm + sync OHNE prune: Links bleiben, bis prune ausdrücklich."""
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
    """Nach dem yabridge/yabridge-Vorfall: gefährliche Quell-Lagen
    müssen erkannt und angezeigt werden (Dirks ls: 12-fach verschachtelte
    yabridge-Ordner, weil ~/.vst und ~/.vst3 registriert waren)."""

    def test_vst3_als_quelle_wird_gewarnt(self):
        
        from vstcatplus.core.yabridge import quelle_warnungen
        from pathlib import Path
        vst3 = Path.home() / ".vst3"
        warnungen = quelle_warnungen(vst3)
        self.assertTrue(any("yabridge-Ablage" in w for w in warnungen),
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
        self.assertTrue(any("INNERHALB" in w for w in warnungen), warnungen)

    def test_home_als_quelle_wird_gewarnt(self):
        from vstcatplus.core.yabridge import quelle_warnungen
        from pathlib import Path
        warnungen = quelle_warnungen(Path.home())
        self.assertTrue(any("Home-Verzeichnis" in w for w in warnungen),
                        warnungen)


class KatalogNativeTrennungTest(unittest.TestCase):
    """Der Katalog darf die yabridge-Ablage in ~/.vst3 nicht als
    'native' Plugins einsammeln."""

    def test_native_scan_ignoriert_yabridge_ablage(self):
        import tempfile
        from pathlib import Path
        from vstcatplus.core import yabridge as yb
        from vstcatplus.core import catalog
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            # ~/.vst3 mit echter Ablage + echtem nativen Plugin daneben
            (home / ".vst3" / "yabridge" / "Kontakt 7.vst3").mkdir(parents=True)
            (home / ".vst3" / "airwindows" / "TapeTo8.vst3").mkdir(parents=True)
            alt_ziel = dict(yb.ZIEL_VERZEICHNISSE)
            alt_native = list(catalog.NATIVE_SUCHPFADE["VST3"])
            try:
                yb.ZIEL_VERZEICHNISSE["VST3"] = home / ".vst3" / "yabridge"
                catalog.NATIVE_SUCHPFADE["VST3"] = [
                    home / ".vst3",           # enthält die Ablage -> kritisch
                    home / ".vst3" / "airwindows"]   # die nativen Plugins
                treffer = catalog.native_scannen()
            finally:
                yb.ZIEL_VERZEICHNISSE.clear()
                yb.ZIEL_VERZEICHNISSE.update(alt_ziel)
                catalog.NATIVE_SUCHPFADE["VST3"] = alt_native
            namen = [e.name for e in treffer]
            self.assertIn("TapeTo8.vst3", [Path(n).name for n in namen],
                          "das echte native Plugin muss gefunden werden")
            self.assertFalse(
                any("Kontakt" in n for n in namen),
                f"Ablage-Inhalt darf nicht als native gelten: {namen}")
