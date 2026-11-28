# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Main window: header (title · tabs · mode toggle right · status),
status corner at the bottom, Simple/Advanced switching any time without restart.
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

from ..core.i18n import t
from ..core.installer_check import PruefErgebnis
from ..core.settings import Einstellungen
from ..core.yabridge import YabridgeCtl, YabridgeError
from . import theme as themen_modul
from .verwaltung import VerwaltungsReiter
from .katalog import KatalogReiter
from .log_view import LogReiter
from .einstellungen import EinstellungsReiter

#: Program logo (128x128 PNG with alpha channel, from Dirk 2026-11-26).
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
        """Central yabridgectl wrapper with the confirmation setting."""
        binary = (self.pruefung.pfad if self.pruefung and self.pruefung.gefunden
                  else self.einstellungen.yabridgectl_pfad or None)
        self.ctl = YabridgeCtl(binary=binary,
                               ask_callback=self._nachfrage)
        return self.ctl

    def _nachfrage(self, befehl: str) -> bool:
        """Nachfragen vor jedem yabridgectl-Lauf.

        Im Einfach-Modus bewusst ausgeschaltet (Festlegung 25.11.2026):
        a simple mode should not ask for confirmation at every step.
        In Advanced mode the setting applies as before.
        Safety prompts (recursion warning, source unregistration,
        blacklist) stay untouched and ask in both modes."""
        if self.modus == "einfach":
            return True
        if not self.einstellungen.nachfragen_vor_lauf:
            return True
        from .dialoge import frage
        return frage(self, "vstCAT+",
                     t("The following yabridgectl run will be executed:\n\n")
                     + f"{befehl}\n\n" + t("Execute?"), standard_nein=True)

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

        # --- header: title · tabs · right side: status + mode toggle ---
        kopf = QWidget(objectName="kopfzeile")
        kopf_liegen = QHBoxLayout(kopf)
        # Header at 1.5x height (2026-11-27, Dirk's request):
        # 48 px Logo + 9 px Rand oben/unten = 66 px statt 44 px.
        # logo fills the height visually (Dirk's correction: logo
        # rescaled from 32 to 48 px after the height increase).
        kopf_liegen.setContentsMargins(12, 9, 12, 9)
        # Logo and title as one fixed unit: title sits DIRECTLY next
        # to the graphic - 0 px, all Qt default spacings (indent, margin,
        # layout spacing) are explicitly set to 0 so nothing
        # invisible spacing sneaks in between.
        marke = QHBoxLayout()
        marke.setContentsMargins(0, 0, 0, 0)
        marke.setSpacing(0)
        if LOGO_DATEI.is_file():
            logo = QLabel()
            logo.setPixmap(QPixmap(str(LOGO_DATEI)).scaled(
                48, 48,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
            logo.setMargin(0)             # remove hidden QLabel insets
            logo.setIndent(0)
            logo.setAlignment(Qt.AlignmentFlag.AlignLeft
                              | Qt.AlignmentFlag.AlignVCenter)
            logo.setSizePolicy(QSizePolicy.Policy.Fixed,
                               QSizePolicy.Policy.Fixed)
            marke.addWidget(logo)
        # Deliberate 2 px gap between graphic and title (Dirk's
        # fine-tuning 2026-11-27); insets stay 0, this is the
        # ONLY spacing.
        marke.addSpacing(2)
        titel = QLabel("vstCAT+", objectName="titel")
        titel.setMargin(0)
        titel.setIndent(0)                # QLabel-indent (Standard >0!)
        titel.setAlignment(Qt.AlignmentFlag.AlignLeft
                           | Qt.AlignmentFlag.AlignVCenter)
        marke.addWidget(titel)
        marke.addSpacing(18)          # gap to the tab bar
        kopf_liegen.addLayout(marke)
        self.status_kopf = QLabel("", objectName="statusHeute")
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.verwaltung = VerwaltungsReiter(self)
        self.katalog_reiter = KatalogReiter(self)
        self.log_reiter = LogReiter(self)
        self.einstellungs_reiter = EinstellungsReiter(self)
        # Catalog focus (2026-11-26): catalog is the first
        # tab, the program starts with it.
        self.tabs.addTab(self.katalog_reiter, t("Catalog"))
        self.tabs.addTab(self.verwaltung, t("Yabridge"))
        self.tabs.addTab(self.log_reiter, t("Log"))
        self.tabs.addTab(self.einstellungs_reiter, t("Settings"))
        self.tabs.currentChanged.connect(self._reiter_gewechselt)
        # Catalog is the start tab: currentChanged fires when it is
        # NOT at startup (no tab change), hence this one direct
        # populated, so the catalog is ready immediately on open.
        self.katalog_reiter.aktualisieren()
        kopf_liegen.addWidget(self.tabs, stretch=1)

        kopf_liegen.addWidget(self.status_kopf)
        # Explicit stretch between status display and buttons: the
        # buttons are guaranteed to stick to the right edge.
        kopf_liegen.addStretch(1)

        # Mode toggle right-aligned (Dirk's rule), exclusive group.
        # Deterministic minimum width (2026-11-27): Qt's
        # sizeHint adds its own minimum width beyond the QSS padding
        # hence fixed: both buttons get the width of the wider
        # label + 14 px (padding + border), identical for both.
        self.knopf_einfach = QPushButton(t("Simple"), checkable=True,
                                         objectName="modusInaktiv")
        self.knopf_fort = QPushButton(t("Advanced"), checkable=True,
                                      objectName="modusInaktiv")
        self.knopf_einfach.setChecked(self.modus == "einfach")
        self.knopf_fort.setChecked(self.modus == "fortgeschritten")
        self.knopf_einfach.toggled.connect(
            lambda an: self._modus_setzen("einfach") if an else None)
        self.knopf_fort.toggled.connect(
            lambda an: self._modus_setzen("fortgeschritten") if an else None)
        # minimum width: wider label + 14 px (padding + border);
        # both buttons equally narrow.
        fm = self.knopf_einfach.fontMetrics()
        knopf_breite = max(fm.horizontalAdvance(t("Simple")),
                           fm.horizontalAdvance(t("Advanced"))) + 14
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
        self._modus_setzen(self.modus)   # initial distribution of views

    # ------------------------------------------------------------------
    def _stil_anwenden(self):
        from PyQt6.QtWidgets import QApplication
        QApplication.instance().setStyleSheet(
            themen_modul.qss(self.theme, self.modus))
        self.knopf_einfach.setObjectName(
            "modusAktiv" if self.modus == "einfach" else "modusInaktiv")
        self.knopf_fort.setObjectName(
            "modusAktiv" if self.modus == "fortgeschritten" else "modusInaktiv")
        # objectName changes apply only after re-styling; enforce explicitly:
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
            f"{t('Ready')} · {t('Mode')}: "
            f"{t('Simple') if modus == 'einfach' else t('Advanced')}")

    def _reiter_gewechselt(self, index: int):
        if self.tabs.widget(index) is self.katalog_reiter:
            self.katalog_reiter.aktualisieren()

    def _status_aktualisieren(self):
        if not self.pruefung:
            self.status_kopf.setText(t("Installation check has not run yet"))
            return
        teile = []
        teile.append(f"yabridge {self.pruefung.version or '?'} "
                     f"{'✓' if self.pruefung.gefunden else '✗'}")
        teile.append(f"Python {self.pruefung.python_version or '?'}")
        teile.append(f"Qt {self.pruefung.qt_version or '?'}")
        if self.pruefung.gefunden:
            teile.append(t("Yabridge management ready"))
        if self.pruefung.offline:
            teile.append(t("yabridge cannot be checked online (offline)"))
        elif self.pruefung.update_verfuegbar:
            teile.append(f"{t('Update')} {self.pruefung.aktuellste_version} {t('available')}")
        self.status_kopf.setText(" · ".join(teile))

    def _warnungen_zeigen(self):
        if not self.pruefung:
            return
        if self.pruefung.gefunden and not self.pruefung.version:
            self._melde(t("yabridgectl was found, but its version "
                        "could not be read (unexpected output)."))
        if self.pruefung.update_verfuegbar:
            self._melde(t("Update notice: installed is {installiert}, "
                       "latest is {aktuell} (official GitHub releases). "
                       "Never download from yabridge.org (fake site), "
                       "only from GitHub.").format(
                           installiert=self.pruefung.version,
                           aktuell=self.pruefung.aktuellste_version))

    def _melde(self, text: str, icon: str = "information"):
        wert = QMessageBox.Icon.Information if icon == "information" \
            else QMessageBox.Icon.Warning
        QMessageBox(wert, "vstCAT+", text, QMessageBox.StandardButton.Ok,
                   self).exec()
