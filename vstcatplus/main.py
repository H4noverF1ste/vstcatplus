# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Programmstart: Pre-Checks (Huhn-Ei für PyQt6 übernimmt preflight.sh),
Installationsprüfung mit Update-Hinweis, Fehl-Ablauf gemäß Arbeitsdokument
(erst fragen → Ordnerwahl → Installationsangebot mit Bestätigung).
"""
from __future__ import annotations

import sys
import tarfile
import time
import tempfile
import urllib.request
from pathlib import Path

from .core.installer_check import (
    RELEASES_URL, ist_systemverzeichnis, pruefen, aur_hinweis,
)
from .core.settings import Einstellungen

REPO = "robbert-vdh/yabridge"   # einziges offizielles Verweisziel


def PyQt6_verfuegbar() -> bool:
    try:
        import PyQt6  # noqa: F401
        return True
    except ImportError:
        return False


def distro_hinweis() -> str:
    """Kleine Kurzanleitung je Distro (liest /etc/os-release)."""
    try:
        release = dict(
            zeile.rstrip("\n").split("=", 1)
            for zeile in open("/etc/os-release") if "=" in zeile)
    except (OSError, ValueError):
        release = {}
    distro_id = release.get("ID", "").strip('"').lower()
    familia = release.get("ID_LIKE", "").strip('"').lower()
    if distro_id in ("arch",) or "arch" in familia:
        return ("Fehlt PyQt6? Auf Arch: sudo pacman -S python python-pyqt6\n"
                "Für yabridge: AUR-Pakete yabridge-bin / yabridge-git.")
    if distro_id in ("fedora",):
        return "Fehlt PyQt6? Auf Fedora: sudo dnf install python3 python3-qt6"
    if distro_id in ("debian", "ubuntu") or "debian" in familia:
        return ("Fehlt PyQt6? Auf Debian/Ubuntu:\n"
                "  sudo apt install python3 python3-pyqt6\n"
                "  (alternativ: python3-pip && pip install --user PyQt6)")
    return ("Fehlt PyQt6? Allgemeiner Weg über pip:\n"
            "  python3 -m pip install --user PyQt6")


def gib_pfad_vom_dialog(eltern):
    from PyQt6.QtWidgets import QFileDialog
    datei, _ = QFileDialog.getOpenFileName(
        eltern, "yabridgectl-Binary wählen",
        str(Path.home() / ".local" / "share" / "yabridge"),
        "yabridgectl (yabridgectl)")
    return datei or None


def frage(eltern, titel: str, text: str,
          standard_nein: bool = True) -> bool:
    """Ja/Nein-Abfrage – durchgehend deutsch beschriftet."""
    from .ui.dialoge import frage as _frage
    return _frage(eltern, titel, text, standard_nein)


def installiere_von_github(eltern, einstellungen) -> bool:
    """Universal-Download-Pfad: Release-Archiv nach
    ~/.local/share/yabridge (rein benutzer-lokal, ohne Root).
    Vor jedem Download: explizite Bestätigung inkl. Abbrechen-Option."""
    from PyQt6.QtWidgets import QMessageBox
    try:
        with urllib.request.urlopen(RELEASES_URL, timeout=5) as antwort:
            import json
            release = json.loads(antwort.read().decode("utf-8"))
    except (OSError, ValueError):
        from .ui.dialoge import melde_warnung
        melde_warnung(
            eltern, "vstCAT+",
            "Kein Netzwerkzugriff auf die GitHub-Releases möglich.\n"
            "Download und Installation sind offline nicht möglich.\n\n"
            "Bitte yabridge selbst installieren (nur über GitHub-Releases, "
            "niemals über yabridge.org).")
        return False
    version = release.get("tag_name", "").lstrip("v")
    # yabridge-Release-Archive heißen yabridge-<ver>.tar.gz (aktuell);
    # .tar.xz bleibt als Fallback akzeptiert.
    assets = release.get("assets", [])
    archiv = next((a for a in assets if a["name"].endswith(".tar.gz")), None)
    if archiv is None:
        archiv = next((a for a in assets
                       if a["name"].endswith(".tar.xz")), None)
    if archiv is None:
        from .ui.dialoge import melde_warnung
        melde_warnung(
            eltern, "vstCAT+",
            f"Für yabridge {version or '?'} wurde kein Release-Archiv "
            "(.tar.gz) auf GitHub gefunden.\n"
            "Bitte yabridge manuell aus den offiziellen GitHub-Releases "
            "installieren (niemals über yabridge.org).")
        return False
    archiv_url = archiv["browser_download_url"]
    confirm = frage(
        eltern, "yabridge installieren?",
        f"yabridge {version or '?'} von GitHub herunterladen und nach\n"
        "~/.local/share/yabridge entpacken?\n\n"
        f"Datei: {archiv['name']}\n\n"
        "Das bleibt vollständig im Benutzerkonto (kein Root, keine "
        "Paketverwaltung).\nAbbrechen, falls du lieber selbst installierst.")
    if not confirm:
        return False
    ziel = Path.home() / ".local" / "share" / "yabridge"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            archiv_datei = Path(tmp) / "yabridge-release.tar"
            with urllib.request.urlopen(archiv_url, timeout=60) as quelle:
                archiv_datei.write_bytes(quelle.read())
            # Entpacken strippt den obersten Archiv-Ordner, damit NICHT
            # ~/.local/share/yabridge/yabridge entsteht (Vorfall 24.11.2026).
            from .core.installer_check import entpacke_release_archiv
            entpacke_release_archiv(archiv_datei, ziel)
    except (OSError, tarfile.TarError) as fehler:
        from .ui.dialoge import melde_warnung
        melde_warnung(eltern, "vstCAT+",
                      f"Download/Entpacken fehlgeschlagen: {fehler}")
        return False
    einstellungen.yabridgectl_pfad = str(ziel / "yabridgectl")
    einstellungen.speichern()
    return True


def start(fenster_klasse=None):
    """Startet die Anwendung; fenster_klasse ist nur für Tests ersetzbar."""
    if not PyQt6_verfuegbar():
        print("PyQt6 fehlt. " + distro_hinweis(), file=sys.stderr)
        sys.exit(2)

    from PyQt6.QtWidgets import QApplication
    from .ui.main_window import HauptFenster

    app = QApplication(sys.argv)

    # Start-Splash (Dirks Wunsch 27.11.2026): pures Logo auf
    # transparentem Grund, fruehestens 2 Sekunden – das GUI startet
    # danach (Was länger dauert, verlängert die Zeit, nie kürzer).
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
            # WA_TranslucentBackground lässt den Transparent-Anteil
            # des PNG durchscheinen: nur das Logo, keine Fläche.
            splash.setAttribute(
                Qt.WidgetAttribute.WA_TranslucentBackground)
            splash.show()
            # Multimonitor-Fix (Dirks 3-Monitor-Setup 27.11.2026):
            # QSplashScreen oeffnet ohne Fensterbezug auf dem
            # hardwaretechnischen Monitor 1. Explizit auf den
            # PRIMAERmonitor zentrieren, wo auch das Programm
            # aufgeht (availableGeometry respektiert Taskleisten).
            geoms = app.primaryScreen().availableGeometry()
            splash.move(geoms.center() - splash.rect().center())
            app.processEvents()
            start_zeit = QElapsedTimer()
            start_zeit.start()
    except Exception:
        splash = None          # ohne Splash startet das Programm trotzdem

    einstellungen = Einstellungen.laden()

    # Log-Groessen-Pruefung VOR dem Fensterbau (Dirks Vorgabe
    # 27.11.2026): Ueberschreitet das fortlaufende Log 1,5 MB,
    # wird es mit Zeitstempel gesichert und geleert. Muss VOR dem
    # Hauptfenster laufen, weil der Log-Reiter die Datei laedt.
    from .core.logbuch import LogBuch
    log_sicherung = LogBuch.start_pruefung()

    # Vorab-Prüfung (ohne Fenster, damit die Meldungen gezielt kommen)
    ergebnis = pruefen(einstellungen.yabridgectl_pfad,
                       einstellungen.update_hinweis)

    fenster = HauptFenster(einstellungen, ergebnis)

    # --- Fehl-Ablauf gemäß Arbeitsdokument ----------------------------
    if not ergebnis.gefunden:
        installiert = frage(
            fenster, "yabridge nicht gefunden",
            "yabridgectl wurde nicht gefunden.\n\n"
            "Ist yabridge auf diesem System installiert?")
        if installiert:
            pfad = gib_pfad_vom_dialog(fenster)
            if pfad:
                einstellungen.yabridgectl_pfad = pfad
                einstellungen.speichern()
                if ist_systemverzeichnis(Path(pfad)):
                    from .ui.dialoge import melde_info
                    melde_info(
                        fenster, "Hinweis zu Systemverzeichnissen",
                        "Der gewählte Pfad liegt in einem Systemverzeichnis.\n"
                        "Empfehlung: Ablage unter ~/.local/share/yabridge "
                        "(Updates ohne Root, keine Versionskonflikte mit der "
                        "Paketverwaltung). Die Wahl bleibt dennoch möglich.")
                ergebnis = pruefen(pfad, einstellungen.update_hinweis)
        else:
            # Distro-Hinweis (Arch) oder universeller Download-Pfad
            with open("/etc/os-release") as fh:
                arch = '"arch"' in fh.read().replace("\n", "").lower()
            hinweis = aur_hinweis(arch)
            if hinweis:
                from .ui.dialoge import melde_info
                melde_info(fenster, "Arch-Linux", hinweis)
            if frage(fenster, "Installation anbieten",
                     "Soll yabridge automatisch aus dem offiziellen "
                     "GitHub-Release installiert werden?\n"
                     "(yabridge.org ist eine Fake-Seite; Download nur über "
                     "GitHub. Bestätigung folgt vor jedem Download.)"):
                if installiere_von_github(fenster, einstellungen):
                    ergebnis = pruefen(einstellungen.yabridgectl_pfad,
                                       einstellungen.update_hinweis)
        fenster.pruefung = ergebnis
        fenster.ctl_erstellen()
        fenster._status_aktualisieren()
        fenster._warnungen_zeigen()

    # Nutzer-Hinweis: Log wurde wegen Groesse gesichert + geleert
    if log_sicherung is not None:
        from .ui.dialoge import melde_info
        melde_info(
            fenster, "Log gesichert und geleert",
            "Das Logbuch war größer als 1,5 MB.\n\n"
            "Es wurde mit Zeitstempel gesichert nach:\n"
            f"{log_sicherung}\n\n"
            "Das Log startet jetzt geleert.")

    # Frühestens 3 Sekunden Splash (Dirks Erhöhung 27.11.2026,
    # war 2 s): Restzeit ruhig abwarten (processEvents hält das
    # Splash dabei lebendig).
    if splash is not None:
        while start_zeit.elapsed() < 3000:
            app.processEvents()
            time.sleep(0.02)
        splash.close()
    # Anwendungsfenster startet IMMER maximiert (Dirks Korrektur
    # 27.11.2026: „maximiert", nicht Vollbild – Titelleiste und
    # Fenstersteuerung bleiben sichtbar, die Taskleiste bleibt frei).
    fenster.showMaximized()
    return app.exec()


if __name__ == "__main__":
    start()
