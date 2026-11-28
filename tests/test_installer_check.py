# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Tests for the installation/update check."""
import unittest
from pathlib import Path

from vstcatplus.core.installer_check import (
    ist_systemverzeichnis, version_vergleichen,
    python_version, qt_version,
)


class LaufzeitTest(unittest.TestCase):
    """Startup check shows Python 3 and Qt 6 instead of Wine (decision
    2026-11-26: the Windows/Wine side is the user's job)."""

    def test_python_version_format(self):
        v = python_version()
        teile = v.split(".")
        self.assertGreaterEqual(len(teile), 3)
        for t in teile:
            self.assertTrue(t.isdigit())

    def test_qt_version_ohne_pyqt6_oder_mit(self):
        # PyQt6 is usually missing in the core test environment: None allowed,
        # otherwise an "x.y.z" version string.
        v = qt_version()
        if v is not None:
            self.assertRegex(v, r"^\d+\.\d+")


class SystemverzeichnisTest(unittest.TestCase):
    def test_erkennung(self):
        self.assertTrue(ist_systemverzeichnis(Path("/usr/bin")))
        self.assertTrue(ist_systemverzeichnis(Path("/usr/local/bin")))
        self.assertFalse(ist_systemverzeichnis(
            Path.home() / ".local" / "share" / "yabridge"))


class VersionsVergleichTest(unittest.TestCase):
    def test_grundvergleiche(self):
        self.assertEqual(version_vergleichen("5.1.1", "5.1.1"), 0)
        self.assertLess(version_vergleichen("5.1.1", "5.2.0"), 0)
        self.assertLess(version_vergleichen("5.9", "5.10"), 0)
        self.assertGreater(version_vergleichen("6.0", "5.99"), 0)


if __name__ == "__main__":
    unittest.main()


class EntpackeReleaseArchivTest(unittest.TestCase):
    """Incident 2026-11-24: archive contains folder 'yabridge/' at
    top level --> extracting directly into ~/.local/share/yabridge
    erzeugte ~/.local/share/yabridge/yabridge (doppelte Verschachtelung).
    entpacke_release_archiv must strip the top-level folder."""

    def _baue_archiv(self, pfad: Path) -> None:
        import tarfile
        with tarfile.open(pfad, "w:gz") as tar:
            for name, inhalt in [
                ("yabridge/yabridgectl", "#!/bin/sh\n"),
                ("yabridge/README.md", "Test\n"),
            ]:
                import io
                info = tarfile.TarInfo(name)
                info.size = len(inhalt)
                tar.addfile(info, io.BytesIO(inhalt.encode("utf-8")))

    def test_obersten_ordner_strippen(self):
        import tempfile
        from vstcatplus.core.installer_check import (
            entpacke_release_archiv,
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            archiv = tmp / "yabridge-9.9.9.tar.gz"
            self._baue_archiv(archiv)
            ziel = tmp / "ziel"
            entpacke_release_archiv(archiv, ziel)
            self.assertTrue((ziel / "yabridgectl").is_file())
            self.assertTrue((ziel / "README.md").is_file())
            self.assertFalse((ziel / "yabridge").exists(),
                             "doppelte Verschachtelung yabridge/yabridge")

    def test_bestehendes_nicht_ueberschreiben(self):
        import tempfile
        from vstcatplus.core.installer_check import (
            entpacke_release_archiv,
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            archiv = tmp / "yabridge-9.9.9.tar.gz"
            self._baue_archiv(archiv)
            ziel = tmp / "ziel"
            ziel.mkdir()
            (ziel / "README.md").write_text("Bestehendes\n")
            entpacke_release_archiv(archiv, ziel)
            self.assertEqual((ziel / "README.md").read_text(),
                             "Bestehendes\n")
            self.assertTrue((ziel / "yabridgectl").is_file())
