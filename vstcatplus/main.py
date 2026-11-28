# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Program start: pre-checks (the PyQt6 chicken-and-egg problem is
handled by preflight.sh), installation check with update notice,
failure flow per the working document (ask first, then folder pick,
then install offer with confirmation).
"""
from __future__ import annotations

import sys
import tarfile
import time
import tempfile
import urllib.request
from pathlib import Path

from .core.i18n import initialisieren, sprache_aufloesen, t
from .core.installer_check import (
    RELEASES_URL, ist_systemverzeichnis, pruefen, aur_hinweis,
)
from .core.settings import Einstellungen

REPO = "robbert-vdh/yabridge"   # the only official reference target


def PyQt6_verfuegbar() -> bool:
    try:
        import PyQt6  # noqa: F401
        return True
    except ImportError:
        return False


def distro_hinweis() -> str:
    """Short quick-install guide per distro (reads /etc/os-release)."""
    try:
        release = dict(
            zeile.rstrip("\n").split("=", 1)
            for zeile in open("/etc/os-release") if "=" in zeile)
    except (OSError, ValueError):
        release = {}
    distro_id = release.get("ID", "").strip('"').lower()
    familia = release.get("ID_LIKE", "").strip('"').lower()
    if distro_id in ("arch",) or "arch" in familia:
        return t("PyQt6 missing? On Arch: sudo pacman -S python "
                 "python-pyqt6\nFor yabridge: AUR packages yabridge-bin / "
                 "yabridge-git.")
    if distro_id in ("fedora",):
        return t("PyQt6 missing? On Fedora: sudo dnf install python3 "
                 "python3-qt6")
    if distro_id in ("debian", "ubuntu") or "debian" in familia:
        return t("PyQt6 missing? On Debian/Ubuntu:\n"
                 "  sudo apt install python3 python3-pyqt6\n"
                 "  (alternative: python3-pip && pip install --user PyQt6)")
    return t("PyQt6 missing? General way via pip:\n"
            "  python3 -m pip install --user PyQt6")


def gib_pfad_vom_dialog(eltern):
    from PyQt6.QtWidgets import QFileDialog
    datei, _ = QFileDialog.getOpenFileName(
        eltern, t("Choose yabridgectl binary"),
        str(Path.home() / ".local" / "share" / "yabridge"),
        t("yabridgectl (yabridgectl)"))
    return datei or None


def frage(eltern, titel: str, text: str,
          standard_nein: bool = True) -> bool:
    """Yes/No query via the shared dialog module."""
    from .ui.dialoge import frage as _frage
    return _frage(eltern, titel, text, standard_nein)


def installiere_von_github(eltern, einstellungen) -> bool:
    """Universal download path: release archive into
    ~/.local/share/yabridge (purely user-local, no root).
    Before every download: explicit confirmation incl. cancel option."""
    from PyQt6.QtWidgets import QMessageBox
    try:
        with urllib.request.urlopen(RELEASES_URL, timeout=5) as antwort:
            import json
            release = json.loads(antwort.read().decode("utf-8"))
    except (OSError, ValueError):
        from .ui.dialoge import melde_warnung
        melde_warnung(
            eltern, "vstCAT+",
            t("No network access to the GitHub releases.\n"
              "Download and installation are not possible offline.\n\n"
              "Please install yabridge yourself (only via GitHub releases, "
              "never via yabridge.org)."))
        return False
    version = release.get("tag_name", "").lstrip("v")
    # yabridge release archives are named yabridge-<ver>.tar.gz (current);
    # .tar.xz stays accepted as fallback.
    assets = release.get("assets", [])
    archiv = next((a for a in assets if a["name"].endswith(".tar.gz")), None)
    if archiv is None:
        archiv = next((a for a in assets
                       if a["name"].endswith(".tar.xz")), None)
    if archiv is None:
        from .ui.dialoge import melde_warnung
        melde_warnung(
            eltern, "vstCAT+",
            t("No release archive (.tar.gz) for yabridge {version} was "
              "found on GitHub.\nPlease install yabridge manually from "
              "the official GitHub releases (never via yabridge.org).")
              .format(version=version or '?'))
        return False
    archiv_url = archiv["browser_download_url"]
    confirm = frage(
        eltern, t("Install yabridge?"),
        t("Download yabridge {version} from GitHub and extract it "
          "into\n~/.local/share/yabridge?\n\n").format(
              version=version or '?')
        + f"{t('File:')} {archiv['name']}\n\n"
        + t("This stays entirely inside the user account (no root, no "
            "package manager).\nCancel if you prefer to install "
            "yourself."))
    if not confirm:
        return False
    ziel = Path.home() / ".local" / "share" / "yabridge"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            archiv_datei = Path(tmp) / "yabridge-release.tar"
            with urllib.request.urlopen(archiv_url, timeout=60) as quelle:
                archiv_datei.write_bytes(quelle.read())
            # Extraction strips the top-level archive folder so NOT
            # ~/.local/share/yabridge/yabridge is created (incident
            # 2026-11-24).
            from .core.installer_check import entpacke_release_archiv
            entpacke_release_archiv(archiv_datei, ziel)
    except (OSError, tarfile.TarError) as fehler:
        from .ui.dialoge import melde_warnung
        melde_warnung(
            eltern, "vstCAT+",
            t("Download/extraction failed: {fehler}").format(fehler=fehler))
        return False
    einstellungen.yabridgectl_pfad = str(ziel / "yabridgectl")
    einstellungen.speichern()
    return True


def start(fenster_klasse=None):
    """Starts the application; fenster_klasse is replaceable for tests only."""
    einstellungen = Einstellungen.laden()
    # Language BEFORE any visible text (setting: system/de/en,
    # fallback English; effective after a restart by design).
    initialisieren(sprache_aufloesen(einstellungen.sprache))

    if not PyQt6_verfuegbar():
        print(t("PyQt6 missing. ") + distro_hinweis(), file=sys.stderr)
        sys.exit(2)

    from PyQt6.QtWidgets import QApplication
    from .ui.main_window import HauptFenster

    app = QApplication(sys.argv)

    # Startup splash (Dirk's request 2026-11-27): pure logo on
    # transparent ground, at least 2 seconds - the GUI starts
    # afterwards (slower startup extends the time, never shortens it).
    splash = None
    start_zeit = None
    try:
        from PyQt6.QtCore import Qt, QElapsedTimer
        from PyQt6.QtGui import QPixmap
        from PyQt6.QtWidgets import QSplashScreen
        from .ui.main_window import LOGO_DATEI
        if LOGO_DATEI.is_file():
            logo = QPixmap(str(LOGO_DATEI)).scaled(
                192, 192,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            splash = QSplashScreen(logo)
            # WA_TranslucentBackground lets the PNG's alpha channel
            # show through: only the logo, no background panel.
            splash.setAttribute(
                Qt.WidgetAttribute.WA_TranslucentBackground)
            splash.show()
            # Multimonitor-Fix (Dirks 3-Monitor-Setup 27.11.2026):
            # QSplashScreen opens without window context on
            # hardware monitor 1. Center explicitly on the
            # PRIMARY monitor, where the program opens too
            # (availableGeometry respects the taskbar).
            geoms = app.primaryScreen().availableGeometry()
            splash.move(geoms.center() - splash.rect().center())
            app.processEvents()
            start_zeit = QElapsedTimer()
            start_zeit.start()
    except Exception:
        splash = None          # without a splash the program still starts

    # Log size check BEFORE building the window (Dirk's rule
    # 2026-11-27): if the continuous log exceeds 1.5 MB,
    # it is backed up with timestamp and emptied. Must run BEFORE
    # the main window because the log tab loads the file.
    from .core.logbuch import LogBuch
    log_sicherung = LogBuch.start_pruefung()

    # Pre-check (no window yet, so messages come in a defined order)
    ergebnis = pruefen(einstellungen.yabridgectl_pfad,
                       einstellungen.update_hinweis)

    fenster = HauptFenster(einstellungen, ergebnis)

    # --- Failure flow per the working document ------------------------
    if not ergebnis.gefunden:
        installiert = frage(
            fenster, t("yabridge not found"),
            t("yabridgectl was not found.\n\n"
              "Is yabridge installed on this system?"))
        if installiert:
            pfad = gib_pfad_vom_dialog(fenster)
            if pfad:
                einstellungen.yabridgectl_pfad = pfad
                einstellungen.speichern()
                if ist_systemverzeichnis(Path(pfad)):
                    from .ui.dialoge import melde_info
                    melde_info(
                        fenster, t("Note about system directories"),
                        t("The chosen path lies in a system "
                          "directory.\nRecommendation: store under "
                          "~/.local/share/yabridge (updates without root, "
                          "no version conflicts with the package manager). "
                          "The choice remains possible anyway."))
                ergebnis = pruefen(pfad, einstellungen.update_hinweis)
        else:
            # Distro hint (Arch) or universal download path
            with open("/etc/os-release") as fh:
                arch = '"arch"' in fh.read().replace("\n", "").lower()
            hinweis = aur_hinweis(arch)
            if hinweis:
                from .ui.dialoge import melde_info
                melde_info(fenster, t("Arch Linux"), hinweis)
            if frage(fenster, t("Offer installation"),
                     t("Should yabridge be installed automatically from "
                       "the official GitHub release?\n(yabridge.org is a "
                       "fake site; download only via GitHub. Confirmation "
                       "follows before every download.)")):
                if installiere_von_github(fenster, einstellungen):
                    ergebnis = pruefen(einstellungen.yabridgectl_pfad,
                                       einstellungen.update_hinweis)
        fenster.pruefung = ergebnis
        fenster.ctl_erstellen()
        fenster._status_aktualisieren()
        fenster._warnungen_zeigen()

    # User notice: log was backed up + emptied due to size
    if log_sicherung is not None:
        from .ui.dialoge import melde_info
        melde_info(
            fenster, t("Log backed up and emptied"),
            t("The log was larger than 1.5 MB.\n\n"
              "It was backed up with timestamp to:\n{pfad}\n\n"
              "The log now starts emptied.").format(pfad=log_sicherung))

    # At least 3 seconds of splash (Dirk's increase 2026-11-27,
    # was 2 s): wait out the remaining time calmly (processEvents
    # keeps the splash alive).
    if splash is not None:
        while start_zeit.elapsed() < 3000:
            app.processEvents()
            time.sleep(0.02)
        splash.close()
    # The application window ALWAYS starts maximized (Dirk's
    # correction 2026-11-27: "maximized", not fullscreen - title
    # bar and window controls stay visible, the taskbar stays free).
    fenster.showMaximized()
    return app.exec()


if __name__ == "__main__":
    start()
