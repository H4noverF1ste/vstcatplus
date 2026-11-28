# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Settings tab: Simple = appearance, catalog data, status overview;
Advanced additionally behavior, installation/checks, system boundary note.
No Wine/installer involvement (decision 2026-11-25: installing Windows
plugins remains the user's job)."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from ..core.i18n import t
from ..core.installer_check import pruefen
from ..core.settings import MODI, THEMEN
from ..core.yabridge import quelle_warnungen
from . import theme as themen_modul
from .dialoge import frage


class EinstellungsReiter(QWidget):
    def __init__(self, fenster):
        super().__init__()
        self.fenster = fenster
        self._aufbauen()
        self.modus_setzen(fenster.modus)

    def _aufbauen(self):
        aeussere = QVBoxLayout(self)
        roll = QScrollArea(widgetResizable=True)
        roll.setWidgetResizable(True)
        innen = QWidget()
        liegen = QVBoxLayout(innen)
        liegen.setContentsMargins(8, 8, 8, 8)

        # view: appearance (both modes)
        karte_ansicht = QGroupBox(t("Appearance"))
        a = QHBoxLayout(karte_ansicht)
        a.addWidget(QLabel(t("Theme:")))
        self.combo_theme = QComboBox()
        self.combo_theme.addItems([t(x) for x in THEMEN])
        self.combo_theme.setCurrentText(
            t(self.fenster.einstellungen.aussehen))
        self.combo_theme.currentTextChanged.connect(self._theme_geaendert)
        a.addWidget(self.combo_theme)
        a.addWidget(QLabel(t("Default mode at startup:")))
        self.combo_modus = QComboBox()
        self.combo_modus.addItems([t(m) for m in MODI])
        idx = (MODI.index(self.fenster.einstellungen.standard_modus)
               if self.fenster.einstellungen.standard_modus in MODI else 0)
        self.combo_modus.setCurrentIndex(idx)
        self.combo_modus.currentIndexChanged.connect(self._modus_geaendert)
        a.addWidget(self.combo_modus)
        # Language choice (0.8.0): takes effect at the next start.
        a.addWidget(QLabel(t("Language:")))
        self.combo_sprache = QComboBox()
        self._sprach_werte = ("system", "de", "en", "fr", "es")
        # Native names on purpose: every language calls itself by its
        # own name, independent of the active GUI language.
        self.combo_sprache.addItems(
            [t("System"), "Deutsch", "English", "Français", "Español"])
        wahl = self.fenster.einstellungen.sprache
        self.combo_sprache.setCurrentIndex(
            self._sprach_werte.index(wahl) if wahl in self._sprach_werte else 0)
        self.combo_sprache.currentIndexChanged.connect(self._sprache_geaendert)
        a.addWidget(self.combo_sprache)
        a.addStretch(1)
        liegen.addWidget(karte_ansicht)

        # view: catalog data (both modes)
        karte_katalog = QGroupBox(t("Catalog data (notes & tags)"))
        k = QVBoxLayout(karte_katalog)
        self.label_datadatei = QLabel(
            t("Catalog data file: ")
            + (self.fenster.einstellungen.katalog_datadatei
               or str(Path.home() / ".local" / "share" / "vstcatplus"
                      / "katalog.json")))
        k.addWidget(self.label_datadatei)
        knopf_export = QPushButton(t("Export now…"))
        knopf_export.clicked.connect(self._katalog_export)
        knopf_import = QPushButton(t("Import from file…"))
        knopf_import.clicked.connect(self._katalog_import)
        z_zeile = QHBoxLayout()
        z_zeile.addWidget(knopf_export)
        z_zeile.addWidget(knopf_import)
        z_zeile.addStretch(1)
        k.addLayout(z_zeile)
        k.addWidget(QLabel(
            t("Additional search paths for the catalog (e.g. your own "
              "plugin collections). Searched immediately; format detection "
              "per find (.lv2 folder → LV2, .vst3 → VST3, .so → VST2, "
              ".clap → CLAP).")))
        self.liste_zusatzpfade = QListWidget()
        self._zusatzpfade_anzeigen()
        k.addWidget(self.liste_zusatzpfade)
        z_knoepfe = QHBoxLayout()
        knopf_pfad_plus = QPushButton(t("Add path…"))
        knopf_pfad_plus.clicked.connect(self._zusatzpfad_hinzufuegen)
        knopf_pfad_minus = QPushButton(t("Remove selection"))
        knopf_pfad_minus.clicked.connect(self._zusatzpfad_entfernen)
        z_knoepfe.addWidget(knopf_pfad_plus)
        z_knoepfe.addWidget(knopf_pfad_minus)
        z_knoepfe.addStretch(1)
        k.addLayout(z_knoepfe)
        liegen.addWidget(karte_katalog)

        # view: installation check (both modes, summary)
        karte_check = QGroupBox(t("Installation check (runs at startup)"))
        c = QVBoxLayout(karte_check)
        c.addWidget(QLabel(
            t("This check runs automatically at every program start "
              "- here is just the summary of the last run.")))
        self.label_check = QLabel(t("not checked yet"))
        self.label_check.setWordWrap(True)
        c.addWidget(self.label_check)
        self.knopf_aktualisieren = QPushButton(
            t("Update now? - download yabridge from GitHub…"))
        self.knopf_aktualisieren.clicked.connect(self._jetzt_aktualisieren)
        self.knopf_aktualisieren.setVisible(False)
        c.addWidget(self.knopf_aktualisieren)
        liegen.addWidget(karte_check)
        self._check_text_setzen()

        # Advanced: behavior
        self.karte_verhalten = QGroupBox(t("Behavior"))
        v = QVBoxLayout(self.karte_verhalten)
        self.check_nachfragen = QCheckBox(
            t("Confirm before every yabridgectl run (Advanced mode only)"))
        self.check_nachfragen.setChecked(
            self.fenster.einstellungen.nachfragen_vor_lauf)
        self.check_nachfragen.toggled.connect(
            lambda an: self._speichern("nachfragen_vor_lauf", an))
        v.addWidget(QLabel(
            t("In Simple mode nothing is ever confirmed (deliberate, "
              "2026-11-25). Safety prompts (risky source, source "
              "unregistration, blacklist) ask in both modes.")))
        self.check_update = QCheckBox(
            t("Show update notice (only with an internet connection)"))
        self.check_update.setChecked(
            self.fenster.einstellungen.update_hinweis)
        self.check_update.toggled.connect(
            lambda an: self._speichern("update_hinweis", an))
        v.addWidget(self.check_nachfragen)
        v.addWidget(self.check_update)
        liegen.addWidget(self.karte_verhalten)

        # Advanced: installation & checks
        self.karte_installation = QGroupBox(t("Installation & checks"))
        i = QVBoxLayout(self.karte_installation)
        self.edit_pfad = QLabel(
            t("yabridgectl path: ")
            + (self.fenster.einstellungen.yabridgectl_pfad
               or t("(automatic)")))
        self.edit_pfad.setWordWrap(True)
        i.addWidget(self.edit_pfad)
        knopf_ordner = QPushButton(
            t("Choose folder for yabridgectl… "
              "(for installations invisible in PATH)"))
        knopf_ordner.clicked.connect(self._yabridgectl_ordner)
        i.addWidget(knopf_ordner)
        i.addWidget(QLabel(
            t("Note: system directories (/usr, /usr/local, /opt) are "
              "possible, but ~/.local/share/yabridge is preferable "
              "(updates without root, no conflicts with the package "
              "manager).")))
        liegen.addWidget(self.karte_installation)

        # Advanced: boundaries
        self.label_grenze = QLabel(
            t("System boundary: only yabridgectl calls, yabridge's own "
              "files and the GUI-owned catalog data file - nothing "
              "outside the user account."))
        self.label_grenze.setWordWrap(True)
        self.label_grenze.setProperty("class", "muted")
        liegen.addWidget(self.label_grenze)
        liegen.addStretch(1)

        roll.setWidget(innen)
        aeussere.addWidget(roll)

    # ------------------------------------------------------------------
    def modus_setzen(self, modus: str):
        fortgeschritten = modus == "fortgeschritten"
        for w in (self.karte_verhalten, self.karte_installation,
                  self.label_grenze):
            w.setVisible(fortgeschritten)

    def _speichern(self, schluessel, wert):
        setattr(self.fenster.einstellungen, schluessel, wert)
        self.fenster.einstellungen.speichern()

    def _theme_geaendert(self, text):
        self._speichern("aussehen", text)
        self._neu_starten_hinweis(
            t("Theme"),
            t("takes effect at the next program start - or restart now."))

    def _modus_geaendert(self, index: int):
        self._speichern("standard_modus", MODI[index])

    def _sprache_geaendert(self, index: int):
        self._speichern("sprache", self._sprach_werte[index])
        self._neu_starten_hinweis(
            t("Language: ") + self.combo_sprache.currentText(),
            t("takes effect at the next program start - or restart now."))

    def _neu_starten_hinweis(self, was: str, zusatz: str = ""):
        QMessageBox.information(
            self, "vstCAT+",
            t("{was} saved. {zusatz}").format(was=was, zusatz=zusatz))

    def _check_text_setzen(self):
        p = self.fenster.pruefung
        if not p:
            self.label_check.setText(t("Check has not run yet."))
            return
        zeilen = [
            f"yabridge {p.version or '?'} – "
            f"{t('found') if p.gefunden else t('NOT found')}"
            + (f" ({p.pfad})" if p.pfad else ""),
            f"Python 3 {p.python_version or t('unknown')}",
            f"Qt 6 {p.qt_version or t('not detectable (PyQt6 missing?)')}",
        ]
        if p.offline:
            zeilen.append(t("Online update check not possible (offline)."))
        elif p.update_verfuegbar:
            zeilen.append(f"{t('Update available:')} {p.aktuellste_version}")
        self.label_check.setText("\n".join(zeilen))
        # only show button if there really is an update
        self.knopf_aktualisieren.setVisible(bool(p.update_verfuegbar))

    def _jetzt_aktualisieren(self):
        """Update button: uses EXACTLY the established install flow
        (GitHub release, .tar.gz, confirmation before every download,
        extraction with top-level-folder stripping into
        ~/.local/share/yabridge - no root). Only conditionally visible,
        if the startup check reported an update."""
        from ..main import installiere_von_github
        from .dialoge import frage
        p = self.fenster.pruefung
        if not p or not p.update_verfuegbar:
            return
        if not frage(self, "vstCAT+ – " + t("Update"),
                     t("Download and install yabridge {version}?\n\n")
                       .format(version=p.aktuellste_version)
                     + t("The flow is the same as the first installation: "
                         "download only from the official GitHub release "
                         "(never from yabridge.org), extraction into "
                         "~/.local/share/yabridge."),
                     standard_nein=True):
            return
        erfolg = installiere_von_github(self, self.fenster.einstellungen)
        if erfolg:
            ergebnis = pruefen(self.fenster.einstellungen.yabridgectl_pfad,
                              self.fenster.einstellungen.update_hinweis)
            self.fenster.pruefung = ergebnis
            self.fenster.ctl_erstellen()
            self.fenster._status_aktualisieren()
            self._check_text_setzen()

    def _yabridgectl_ordner(self):
        datei, _ = QFileDialog.getOpenFileName(
            self, t("Choose yabridgectl binary"), str(Path.home()),
            t("yabridgectl (yabridgectl)"))
        if datei:
            self._speichern("yabridgectl_pfad", datei)
            self.edit_pfad.setText(f"{t('yabridgectl binary:')} {datei}")
            ergebnis = pruefen(datei,
                               self.fenster.einstellungen.update_hinweis)
            self.fenster.pruefung = ergebnis
            self.fenster.ctl_erstellen()
            self._check_text_setzen()
            self.fenster._status_aktualisieren()

    def _katalog_export(self):
        datei, _ = QFileDialog.getSaveFileName(
            self, t("Export catalog data"),
            "vstcatplus-katalog.json", t("JSON (*.json)"))
        if datei:
            self.fenster.katalog_reiter.katalog.exportieren(datei)

    def _katalog_import(self):
        datei, _ = QFileDialog.getOpenFileName(
            self, t("Import catalog data"), "", t("JSON (*.json)"))
        if datei:
            self.fenster.katalog_reiter.katalog.importieren(datei)
            self.fenster.katalog_reiter.aktualisieren()

    # -- catalog extra paths ------------------------------------------
    def _zusatzpfade_anzeigen(self):
        self.liste_zusatzpfade.clear()
        for pfad in self.fenster.einstellungen.katalog_zusatzpfade:
            eintrag = QListWidgetItem(pfad)
            self.liste_zusatzpfade.addItem(eintrag)

    def _zusatzpfad_hinzufuegen(self):
        ordner = QFileDialog.getExistingDirectory(
            self, t("Choose extra path for the catalog"), str(Path.home()))
        if not ordner:
            return
        pfad = str(Path(ordner))
        pfade = list(self.fenster.einstellungen.katalog_zusatzpfade)
        if pfad in pfade:
            QMessageBox.information(self, "vstCAT+",
                                   t("This path is already registered."))
            return
        # Safety check like sources (recursion/home protection):
        # risky locations only after explicit confirmation.
        warnungen = quelle_warnungen(Path(pfad))
        if warnungen:
            text = (t("⚠ WARNING - this extra path is risky:\n\n")
                    + "\n\n".join("- " + w for w in warnungen)
                    + t("\n\nThe catalog searches it read-only. "
                        "Add anyway?"))
            if not frage(self, "vstCAT+", text, standard_nein=True):
                return
        pfade.append(pfad)
        self._zusatzpfade_speichern(pfade)

    def _zusatzpfad_entfernen(self):
        eintrag = self.liste_zusatzpfade.currentItem()
        if not eintrag:
            return
        pfade = list(self.fenster.einstellungen.katalog_zusatzpfade)
        if eintrag.text() in pfade:
            pfade.remove(eintrag.text())
        self._zusatzpfade_speichern(pfade)

    def _zusatzpfade_speichern(self, pfade):
        self.fenster.einstellungen.katalog_zusatzpfade = pfade
        self.fenster.einstellungen.speichern()
        self._zusatzpfade_anzeigen()
        # immediate effect: reload the catalog right away
        self.fenster.katalog_reiter.aktualisieren()
