# Version: 0.9.2 (vergeben von Dirk Arnicke, 07.12.2026)
"""Catalog tab (pillar 2): full plugin library with fixed columns.

Name · Image · Format · Origin · Tags · Notes · Status (fixed column
widths, identical in both modes). Simple: plain list, editing via
double-click. Advanced: additionally inline editing (save note,
add tag) and import/export of the catalog data.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from ..core.catalog import (STANDARD_DATADATEI, Katalog, bild_entscheidung,
                             bild_lade_hinweis)
from ..core.i18n import t
from . import theme as themen_modul
from .bild_dialog import BildDialog

SPALTEN = ["Name", "Image", "Format", "Origin", "Tags", "Notes", "Status"]
BREITEN = [190, 84, 70, 130, 260, 380, 150]

#: Column indices (shift with the image column)
SPALTE_BILD = 1
SPALTE_HERKUNFT = 3
SPALTE_TAGS = 4
SPALTE_NOTIZ = 5
SPALTE_STATUS = 6


class KatalogReiter(QWidget):
    def __init__(self, fenster):
        super().__init__()
        self.fenster = fenster
        einstellungen = fenster.einstellungen
        datadatei = (einstellungen.katalog_datadatei or str(STANDARD_DATADATEI))
        self.katalog = Katalog(datadatei=datadatei)
        self._aufbauen()
        self.modus_setzen(fenster.modus)

    # ------------------------------------------------------------------
    def _aufbauen(self):
        liegen = QVBoxLayout(self)
        liegen.setContentsMargins(8, 8, 8, 8)

        # toolbar: search + three filters (fixed set, both modes)
        werkzeug = QHBoxLayout()
        self.suche = QLineEdit()
        self.suche.setPlaceholderText(t("Search: name, vendor, tag …"))
        self.suche.textChanged.connect(self.aktualisieren)
        self.filter_format = QComboBox()
        self.filter_format.addItems([t("Format: all"), "VST2", "VST3", "CLAP", "LV2"])
        self.filter_format.currentIndexChanged.connect(self.aktualisieren)
        self.filter_herkunft = QComboBox()
        # Origin values stay German in the DATA layer (they are part of
        # the persistent keys); the display layer translates them.
        self.herkunft_werte = ("native", "gebridgt (Wine)")
        self.filter_herkunft.addItems(
            [t("Origin: all")] + [t(w) for w in self.herkunft_werte])
        self.filter_herkunft.currentIndexChanged.connect(self.aktualisieren)
        self.filter_tag = QComboBox()
        self.filter_tag.currentIndexChanged.connect(self.aktualisieren)
        werkzeug.addWidget(self.suche, stretch=1)
        werkzeug.addWidget(self.filter_format)
        werkzeug.addWidget(self.filter_herkunft)
        werkzeug.addWidget(self.filter_tag)
        # Advanced: catalog import/export in the toolbar
        self.knopf_export = QPushButton(t("Export catalog data"))
        self.knopf_export.clicked.connect(self._export)
        self.knopf_import = QPushButton(t("Import catalog data…"))
        self.knopf_import.clicked.connect(self._import)
        werkzeug.addWidget(self.knopf_export)
        werkzeug.addWidget(self.knopf_import)
        self.zaehler = QLabel("")
        liegen.addLayout(werkzeug)
        liegen.addWidget(self.zaehler)

        # list with fixed column widths
        self.tabelle = QTableWidget(0, len(SPALTEN))
        self.tabelle.setHorizontalHeaderLabels([t(s) for s in SPALTEN])
        self.tabelle.verticalHeader().setVisible(False)
        # 1.5x row height (57 px instead of default ~38), icon 72x72.
        self.tabelle.verticalHeader().setDefaultSectionSize(57)
        self.tabelle.setIconSize(QSize(72, 72))
        self.tabelle.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked |
                                     QTableWidget.EditTrigger.EditKeyPressed)
        self.tabelle.setWordWrap(False)
        self.tabelle.cellChanged.connect(self._zelle_geaendert)
        # double-click on the image column: pick image (not editable
        # as text, hence a dedicated click channel)
        self.tabelle.cellDoubleClicked.connect(self._zelle_doppelklick)
        kopf = self.tabelle.horizontalHeader()
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        for i, breite in enumerate(BREITEN):
            self.tabelle.setColumnWidth(i, breite)
        liegen.addWidget(self.tabelle, stretch=1)

        # Advanced: inline editing below the list
        self.bearbeiten = QWidget()
        b_liegen = QHBoxLayout(self.bearbeiten)
        b_liegen.setContentsMargins(0, 6, 0, 0)
        self.knopf_notiz = QPushButton(t("Save note"))
        self.knopf_notiz.clicked.connect(self._notiz_speichern)
        self.knopf_tag_plus = QPushButton(t("+ Add tag…"))
        self.knopf_tag_plus.clicked.connect(self._tag_hinzufuegen)
        self.knopf_tag_minus = QPushButton(t("Remove tag"))
        self.knopf_tag_minus.clicked.connect(self._tag_entfernen)
        b_liegen.addWidget(self.knopf_notiz)
        b_liegen.addWidget(self.knopf_tag_plus)
        b_liegen.addWidget(self.knopf_tag_minus)
        b_liegen.addStretch(1)
        liegen.addWidget(self.bearbeiten)

    def modus_setzen(self, modus: str):
        fortgeschritten = modus == "fortgeschritten"
        self.knopf_export.setVisible(fortgeschritten)
        self.knopf_import.setVisible(fortgeschritten)
        self.bearbeiten.setVisible(fortgeschritten)
        if not fortgeschritten:
            # Simple: editing only via double-click into the cell
            self.tabelle.setEditTriggers(
                QTableWidget.EditTrigger.DoubleClicked |
                QTableWidget.EditTrigger.EditKeyPressed)

    # ------------------------------------------------------------------
    def aktualisieren(self):
        zusatzpfade = self.fenster.einstellungen.katalog_zusatzpfade
        self.katalog.aktualisieren(zusatzpfade)
        self._tags_aktualisieren()
        liste = self.katalog.suchen(
            text=self.suche.text(),
            format_=self._filterwert(self.filter_format),
            herkunft=self._herkunftswert(),
            tag=self._filterwert(self.filter_tag))
        self.tabelle.setRowCount(len(liste))
        thema = self.fenster.theme
        for zeile, eintrag in enumerate(liste):
            farbe_flags = None
            items = [eintrag.name, "", eintrag.format, t(eintrag.herkunft),
                     " ".join("#" + tg for tg in eintrag.tags), eintrag.notiz,
                     t("✗ disabled") if eintrag.deaktiviert else t("✓ active")]
            bild_pfad = self.katalog.bild_pfad(eintrag.schluessel)
            for spalte, text in enumerate(items):
                zelle = QTableWidgetItem(text)
                zelle.setData(0x0100, eintrag.schluessel)   # UserRole
                if spalte == SPALTE_BILD:      # image (not text-editable)
                    zelle.setFlags(
                        zelle.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    if bild_pfad:
                        zelle.setIcon(QIcon(QPixmap(str(bild_pfad))))
                    else:
                        zelle.setText("–")
                        zelle.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if spalte == SPALTE_HERKUNFT:  # color the origin badge
                    ist_native = eintrag.herkunft == "native"
                    zelle.setBackground(QColor(thema["native_bg" if ist_native
                                                  else "bridged_bg"]))
                    zelle.setForeground(QColor(
                        thema["gruen_text" if ist_native
                              else "bridged_tx"]))
                if spalte == SPALTE_STATUS and eintrag.deaktiviert:
                    zelle.setForeground(QColor(thema["rot"]))
                self.tabelle.setItem(zeile, spalte, zelle)
        self.zaehler.setText(
            t("{n} of {total} entries · origin: \"native\" = runs "
              "directly under Linux · \"bridged (Wine)\" = embedded "
              "via yabridge").format(
                n=len(liste), total=len(self.katalog.eintraege)))

    def _tags_aktualisieren(self):
        aktuell = self.filter_tag.currentText()
        self.filter_tag.blockSignals(True)
        self.filter_tag.clear()
        self.filter_tag.addItem(t("Tag: all"))
        for tag in self.katalog.alle_tags():
            self.filter_tag.addItem(tag)
        index = self.filter_tag.findText(aktuell)
        self.filter_tag.setCurrentIndex(max(0, index))
        self.filter_tag.blockSignals(False)

    @staticmethod
    def _filterwert(combo: QComboBox) -> str:
        text = combo.currentText()
        return "all" if text.split(": ")[-1] == t("all") else text

    def _herkunftswert(self) -> str:
        """Maps the translated display value back to the data value."""
        anzeige = self.filter_herkunft.currentText()
        for wert in self.herkunft_werte:
            if t(wert) == anzeige:
                return wert
        return "all"

    def _schluessel(self, zeile: int) -> str | None:
        zelle = self.tabelle.item(zeile, 0)
        return zelle.data(0x0100) if zelle else None

    def _zelle_doppelklick(self, zeile: int, spalte: int):
        """Double-click special cases: image column opens the picker dialog.

        Images already in catalog format are adopted directly; all
        others first go through the crop & resize dialog (no external
        image editing needed anymore).
        """
        if spalte != SPALTE_BILD:
            return
        schluessel = self._schluessel(zeile)
        if not schluessel:
            return
        datei, _ = QFileDialog.getOpenFileName(
            self, t("Choose plugin image"), "",
            t("Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif "
              "*.tif *.tiff)"))
        if not datei:
            return
        quelldatei = Path(datei)
        entscheidung = bild_entscheidung(quelldatei)
        if entscheidung not in ("ok", "editor"):
            QMessageBox.warning(self, "vstCAT+ – Bild", entscheidung)
            return
        if entscheidung == "editor":
            try:
                dialog = BildDialog(quelldatei, self)
            except ValueError as fehler:
                nachricht = str(fehler)
                hinweis = bild_lade_hinweis(quelldatei.suffix)
                if hinweis:
                    nachricht += "\n\n" + hinweis
                QMessageBox.warning(self, "vstCAT+ – Bild", nachricht)
                return
            if (dialog.exec() != QDialog.DialogCode.Accepted
                    or dialog.ergebnis is None):
                return
            quelldatei = dialog.ergebnis
            fehler = self.katalog.bild_setzen(schluessel, quelldatei,
                                              pruefen=False)
        else:
            fehler = self.katalog.bild_setzen(schluessel, quelldatei)
        if fehler:
            QMessageBox.warning(self, "vstCAT+ – Bild", fehler)
            return
        self.aktualisieren()

    def _zelle_geaendert(self, zeile: int, spalte: int):
        if spalte not in (SPALTE_TAGS, SPALTE_NOTIZ):
            return
        schluessel = self._schluessel(zeile)
        if not schluessel:
            return
        text = self.tabelle.item(zeile, spalte).text().strip()
        if schluessel not in self.katalog.eintraege:
            return
        if spalte == SPALTE_NOTIZ:             # notes column
            self.katalog.notiz_setzen(schluessel, text)
        else:                               # tags column: comma separated
            tags = [t.strip().lstrip("#") for t in text.split(",") if t.strip()]
            self.katalog.eintraege[schluessel].tags = tags
            self.katalog.speichern()
            # re-render the cell canonically (with "#") and the
            # update the tag filter combo immediately
            self.tabelle.blockSignals(True)
            self.tabelle.item(zeile, spalte).setText(
                " ".join("#" + t for t in tags))
            self.tabelle.blockSignals(False)
            self._tags_aktualisieren()

    def _notiz_speichern(self):
        zeile = self.tabelle.currentRow()
        if zeile < 0:
            return
        schluessel = self._schluessel(zeile)
        text = (self.tabelle.item(zeile, SPALTE_NOTIZ).text()
                if self.tabelle.item(zeile, SPALTE_NOTIZ) else "")
        self.katalog.notiz_setzen(schluessel, text)
        QMessageBox.information(
            self, "vstCAT+", t("Note saved (GUI-owned data file)."))

    def _tag_hinzufuegen(self):
        zeile = self.tabelle.currentRow()
        if zeile < 0:
            return
        schluessel = self._schluessel(zeile)
        text, ok = QInputDialogHelfer.getTag(self)
        if ok and text:
            self.katalog.tag_hinzufuegen(schluessel, text)
            self.aktualisieren()

    def _tag_entfernen(self):
        zeile = self.tabelle.currentRow()
        if zeile < 0:
            return
        schluessel = self._schluessel(zeile)
        tags = self.katalog.eintraege[schluessel].tags
        if not tags:
            return
        tag = tags[0]
        self.katalog.tag_entfernen(schluessel, tag)
        self.aktualisieren()

    def _export(self):
        datei, _ = QFileDialog.getSaveFileName(
            self, t("Export catalog data"), "vstcatplus-katalog.json",
            t("JSON (*.json)"))
        if datei:
            self.katalog.exportieren(datei)
            QMessageBox.information(
                self, "vstCAT+",
                t("Catalog data exported to {datei}.").format(datei=datei))

    def _import(self):
        datei, _ = QFileDialog.getOpenFileName(
            self, t("Import catalog data"), "", t("JSON (*.json)"))
        if datei:
            anzahl = self.katalog.importieren(datei)
            QMessageBox.information(
                self, "vstCAT+",
                t("{anzahl} entries read; notes/tags adopted for "
                  "known plugins.").format(anzahl=anzahl))
            self.aktualisieren()


class QInputDialogHelfer:
    @staticmethod
    def getTag(elter):
        from PyQt6.QtWidgets import QInputDialog
        return QInputDialog.getText(
            elter, "vstCAT+", t('Add tag (without "#"):'))
