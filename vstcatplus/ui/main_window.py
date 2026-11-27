# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Hauptfenster: Kopfzeile (Titel · Reiter · Modus-Toggle rechts · Status),
Statusecke unten, Umschaltung Einfach/Fortgeschritten jederzeit ohne Neustart.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (
    QButtonGroup, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
    QPushButton, QSizePolicy, QStatusBar, QTabWidget, QVBoxLayout,
    QWidget,
)

from ..core.installer_check import PruefErgebnis
from ..core.settings import Einstellungen
from ..core.yabridge import YabridgeCtl, YabridgeError
from . import theme as themen_modul
from .verwaltung import VerwaltungsReiter
from .katalog import KatalogReiter
from .log_view import LogReiter
from .einstellungen import EinstellungsReiter

#: Programm-Logo (128×128 PNG mit Alphakanal, von Dirk 26.11.2026).
LOGO_DATEI = Path(__file__).resolve().parent.parent / "assets" / "logo.png"


class HauptFenster(QMainWindow):
    def __init__(self, einstellungen: Einstellungen,
                 pruefung: Optional[PruefErgebnis] = None):
        super().__init__()
        self.einstellungen = einstellungen
        self.pruefung = pruefung
        self.modus = einstellungen.standard_modus      # "einfach" | "fortgeschritten"
        if self.modus not in ("einfach", "fortgeschritten"):
            self.modus = "einfach"
        self.log_reiter_verbunden = False
        self._theme_festlegen()
        self.setWindowTitle("vstCAT+")
        if LOGO_DATEI.is_file():
            self.setWindowIcon(QIcon(str(LOGO_DATEI)))
        self.resize(1280, 720)
        self._aufbauen()
        self.ctl_erstellen()
        self._status_aktualisieren()
        self._warnungen_zeigen()

    def ctl_erstellen(self):
        """Zentraler yabridgectl-Wrapper mit Nachfrage-Einstellung."""
        binary = (self.pruefung.pfad if self.pruefung and self.pruefung.gefunden
                  else self.einstellungen.yabridgectl_pfad or None)
        self.ctl = YabridgeCtl(binary=binary,
                               ask_callback=self._nachfrage)
        return self.ctl

    def _nachfrage(self, befehl: str) -> bool:
        """Nachfragen vor jedem yabridgectl-Lauf.

        Im Einfach-Modus bewusst ausgeschaltet (Festlegung 25.11.2026):
        ein einfacher Modus soll nicht bei jedem Schritt nachfragen.
        Im Fortgeschritten-Modus gilt die Einstellung wie bisher.
        Sicherheits-Rückfragen (Rekurs-Warnung, Quell-Abmeldung,
        Blacklist) bleiben davon unberührt und fragen in beiden Modi."""
        if self.modus == "einfach":
            return True
        if not self.einstellungen.nachfragen_vor_lauf:
            return True
        from .dialoge import frage
        return frage(self, "vstCAT+",
                     "Folgender yabridgectl-Lauf wird ausgeführt:\n\n"
                     f"{befehl}\n\nAusführen?", standard_nein=True)

    # ------------------------------------------------------------------
    def _theme_festlegen(self):
        name = self.einstellungen.aussehen
        self.theme_name = name if name in themen_modul.VERFUEGBARE_THEMES else "dunkel"
        self.theme = themen_modul.VERFUEGBARE_THEMES[self.theme_name]

    def _aufbauen(self):
        zentrum = QWidget()
        liegen = QVBoxLayout(zentrum)
        liegen.setContentsMargins(0, 0, 0, 0)
        liegen.setSpacing(0)

        # --- Kopfzeile: Titel · Reiter · rechts: Status + Modus-Toggle ---
        kopf = QWidget(objectName="kopfzeile")
        kopf_liegen = QHBoxLayout(kopf)
        # Kopfzeile auf 1,5-fache Höhe (27.11.2026, Dirks Wunsch):
        # 48 px Logo + 9 px Rand oben/unten = 66 px statt 44 px.
        # Logo füllt die Höhe optisch aus (Dirks Korrektur: Logo
        # nach der Höhenvergrößerung von 32 auf 48 px mitskaliert).
        kopf_liegen.setContentsMargins(12, 9, 12, 9)
        # Logo und Titel als feste Einheit: Titel sitzt DIREKT neben
        # der Grafik – 0 px, alle Qt-Standardabstände (indent, margin,
        # Layout-Spacing) werden explizit auf 0 gesetzt, damit nichts
        # Unsichtbares dazwischen funkt.
        marke = QHBoxLayout()
        marke.setContentsMargins(0, 0, 0, 0)
        marke.setSpacing(0)
        if LOGO_DATEI.is_file():
            logo = QLabel()
            logo.setPixmap(QPixmap(str(LOGO_DATEI)).scaled(
                48, 48,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
            logo.setMargin(0)             # versteckte QLabel-Insets weg
            logo.setIndent(0)
            logo.setAlignment(Qt.AlignmentFlag.AlignLeft
                              | Qt.AlignmentFlag.AlignVCenter)
            logo.setSizePolicy(QSizePolicy.Policy.Fixed,
                               QSizePolicy.Policy.Fixed)
            marke.addWidget(logo)
        # Bewusster 2-px-Abstand zwischen Grafik und Titel (Dirks
        # Feinschliff 27.11.2026); Insets bleiben 0, das hier ist der
        # EINZIGE Abstand.
        marke.addSpacing(2)
        titel = QLabel("vstCAT+", objectName="titel")
        titel.setMargin(0)
        titel.setIndent(0)                # QLabel-indent (Standard >0!)
        titel.setAlignment(Qt.AlignmentFlag.AlignLeft
                           | Qt.AlignmentFlag.AlignVCenter)
        marke.addWidget(titel)
        marke.addSpacing(18)          # Luft zur Reiterleiste
        kopf_liegen.addLayout(marke)
        self.status_kopf = QLabel("", objectName="statusHeute")
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.verwaltung = VerwaltungsReiter(self)
        self.katalog_reiter = KatalogReiter(self)
        self.log_reiter = LogReiter(self)
        self.einstellungs_reiter = EinstellungsReiter(self)
        # Schwerpunkt Katalog (26.11.2026): Katalog ist der erste
        # Reiter, das Programm startet mit ihm.
        self.tabs.addTab(self.katalog_reiter, "Katalog")
        self.tabs.addTab(self.verwaltung, "Yabridge")
        self.tabs.addTab(self.log_reiter, "Log")
        self.tabs.addTab(self.einstellungs_reiter, "Einstellungen")
        self.tabs.currentChanged.connect(self._reiter_gewechselt)
        # Katalog ist der Start-Reiter: currentChanged feuert beim
        # Start NICHT (kein Reiterwechsel), deshalb einmal direkt
        # füllen, damit der Katalog beim Öffnen sofort steht.
        self.katalog_reiter.aktualisieren()
        kopf_liegen.addWidget(self.tabs, stretch=1)

        kopf_liegen.addWidget(self.status_kopf)
        # Expliziter Streck zwischen Statusanzeige und Knöpfen: die
        # Knöpfe kleben damit garantiert am rechten Rand.
        kopf_liegen.addStretch(1)

        # Modus-Toggle rechtsbündig (Dirks Vorgabe), exklusive Gruppe.
        # Minimalbreite deterministisch gesetzt (27.11.2026): Qts
        # sizeHint fügt jenseits des QSS-Paddings eigene Mindestbreite
        # hinzu – deshalb fix: beide Knöpfe auf die Breite des breiteren
        # Labels + 14 px (Padding + Rand), identisch für beide.
        self.knopf_einfach = QPushButton("Einfach", checkable=True,
                                         objectName="modusInaktiv")
        self.knopf_fort = QPushButton("Fortgeschritten", checkable=True,
                                      objectName="modusInaktiv")
        self.knopf_einfach.setChecked(self.modus == "einfach")
        self.knopf_fort.setChecked(self.modus == "fortgeschritten")
        self.knopf_einfach.toggled.connect(
            lambda an: self._modus_setzen("einfach") if an else None)
        self.knopf_fort.toggled.connect(
            lambda an: self._modus_setzen("fortgeschritten") if an else None)
        # Minimalbreite: breiteres Label + 14 px (Padding+Rand);
        # beide Knöpfe identisch schmal.
        fm = self.knopf_einfach.fontMetrics()
        knopf_breite = max(fm.horizontalAdvance("Einfach"),
                           fm.horizontalAdvance("Fortgeschritten")) + 14
        self.knopf_einfach.setFixedWidth(knopf_breite)
        self.knopf_fort.setFixedWidth(knopf_breite)
        kopf_liegen.addWidget(self.knopf_einfach)
        kopf_liegen.addWidget(self.knopf_fort)

        liegen.addWidget(kopf)
        liegen.addWidget(self.tabs, stretch=1)

        self.statuszeile = QStatusBar()
        self.setStatusBar(self.statuszeile)

        self.setCentralWidget(zentrum)
        self._stil_anwenden()
        self._modus_setzen(self.modus)   # initial Verteilung der Sichten

    # ------------------------------------------------------------------
    def _stil_anwenden(self):
        from PyQt6.QtWidgets import QApplication
        QApplication.instance().setStyleSheet(
            themen_modul.qss(self.theme, self.modus))
        self.knopf_einfach.setObjectName(
            "modusAktiv" if self.modus == "einfach" else "modusInaktiv")
        self.knopf_fort.setObjectName(
            "modusAktiv" if self.modus == "fortgeschritten" else "modusInaktiv")
        # objectName-Änderung zieht erst nach Neu-Styling; explizit erzwingen:
        for knopf in (self.knopf_einfach, self.knopf_fort):
            knopf.style().unpolish(knopf)
            knopf.style().polish(knopf)

    def _modus_setzen(self, modus: str):
        if modus not in ("einfach", "fortgeschritten"):
            return
        vorher = self.modus
        self.modus = modus
        self.knopf_einfach.setChecked(modus == "einfach")
        self.knopf_fort.setChecked(modus == "fortgeschritten")
        if vorher != modus:
            self._stil_anwenden()
        self.verwaltung.modus_setzen(modus)
        self.katalog_reiter.modus_setzen(modus)
        self.log_reiter.modus_setzen(modus)
        self.einstellungs_reiter.modus_setzen(modus)
        self.statuszeile.showMessage(
            f"Bereit · Modus: {'Einfach' if modus == 'einfach' else 'Fortgeschritten'}")

    def _reiter_gewechselt(self, index: int):
        if self.tabs.widget(index) is self.katalog_reiter:
            self.katalog_reiter.aktualisieren()

    def _status_aktualisieren(self):
        if not self.pruefung:
            self.status_kopf.setText("Installationsprüfung noch nicht ausgeführt")
            return
        teile = []
        teile.append(f"yabridge {self.pruefung.version or '?'} "
                     f"{'✓' if self.pruefung.gefunden else '✗'}")
        teile.append(f"Python {self.pruefung.python_version or '?'}")
        teile.append(f"Qt {self.pruefung.qt_version or '?'}")
        if self.pruefung.gefunden:
            teile.append("Yabridge-Verwaltung bereit")
        if self.pruefung.offline:
            teile.append("yabridge online nicht prüfbar (offline)")
        elif self.pruefung.update_verfuegbar:
            teile.append(f"Update {self.pruefung.aktuellste_version} verfügbar")
        self.status_kopf.setText(" · ".join(teile))

    def _warnungen_zeigen(self):
        if not self.pruefung:
            return
        if self.pruefung.gefunden and not self.pruefung.version:
            self._melde("yabridgectl wurde gefunden, aber die Version "
                        "konnte nicht gelesen werden (unerwartete Ausgabe).")
        if self.pruefung.update_verfuegbar:
            self._melde(f"Update-Hinweis: installiert ist "
                       f"{self.pruefung.version}, aktuell ist "
                       f"{self.pruefung.aktuellste_version} "
                       "(offizielle GitHub-Releases). Download niemals "
                       "über yabridge.org (Fake-Seite), nur über GitHub.")

    def _melde(self, text: str, icon: str = "information"):
        wert = QMessageBox.Icon.Information if icon == "information" \
            else QMessageBox.Icon.Warning
        QMessageBox(wert, "vstCAT+", text, QMessageBox.StandardButton.Ok,
                   self).exec()
