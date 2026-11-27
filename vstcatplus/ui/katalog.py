# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Katalog-Reiter (Säule 2): volle Plugin-Bibliothek mit festen Spalten.

Name · Format · Herkunft · Tags · Notizen · Status (feste Spaltenbreiten,
identisch in beiden Modi). Einfach: schlichte Liste, Bearbeitung per
Doppelklick. Fortgeschritten: zusätzlich Inline-Bearbeitung (Notiz
speichern, Tag hinzufügen) und Import/Export der Katalogdaten.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from ..core.catalog import STANDARD_DATADATEI, Katalog
from . import theme as themen_modul

SPALTEN = ["Name", "Bild", "Format", "Herkunft", "Tags", "Notizen", "Status"]
BREITEN = [190, 84, 70, 130, 260, 380, 150]

#: Spalten-Indizes (verschieben sich mit der Bild-Spalte)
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

        # Werkzeugleiste: Suche + drei Filter (fester Zug, beide Modi)
        werkzeug = QHBoxLayout()
        self.suche = QLineEdit()
        self.suche.setPlaceholderText("Suche: Name, Hersteller, Tag …")
        self.suche.textChanged.connect(self.aktualisieren)
        self.filter_format = QComboBox()
        self.filter_format.addItems(["Format: alle", "VST2", "VST3", "CLAP", "LV2"])
        self.filter_format.currentIndexChanged.connect(self.aktualisieren)
        self.filter_herkunft = QComboBox()
        self.filter_herkunft.addItems(["Herkunft: alle", "native",
                                       "gebridgt (Wine)"])
        self.filter_herkunft.currentIndexChanged.connect(self.aktualisieren)
        self.filter_tag = QComboBox()
        self.filter_tag.currentIndexChanged.connect(self.aktualisieren)
        werkzeug.addWidget(self.suche, stretch=1)
        werkzeug.addWidget(self.filter_format)
        werkzeug.addWidget(self.filter_herkunft)
        werkzeug.addWidget(self.filter_tag)
        # Fortgeschritten: Katalogdaten-Import/Export in der Werkzeugleiste
        self.knopf_export = QPushButton("Katalogdaten exportieren")
        self.knopf_export.clicked.connect(self._export)
        self.knopf_import = QPushButton("Katalogdaten importieren…")
        self.knopf_import.clicked.connect(self._import)
        werkzeug.addWidget(self.knopf_export)
        werkzeug.addWidget(self.knopf_import)
        self.zaehler = QLabel("")
        liegen.addLayout(werkzeug)
        liegen.addWidget(self.zaehler)

        # Liste mit festen Spaltenbreiten
        self.tabelle = QTableWidget(0, len(SPALTEN))
        self.tabelle.setHorizontalHeaderLabels(SPALTEN)
        self.tabelle.verticalHeader().setVisible(False)
        # 1,5-fache Zeilenhöhe (57 px statt Standard ~38), Icon 72×72.
        self.tabelle.verticalHeader().setDefaultSectionSize(57)
        self.tabelle.setIconSize(QSize(72, 72))
        self.tabelle.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked |
                                     QTableWidget.EditTrigger.EditKeyPressed)
        self.tabelle.setWordWrap(False)
        self.tabelle.cellChanged.connect(self._zelle_geaendert)
        # Doppelklick auf die Bild-Spalte: Bild auswählen (nicht editierbar
        # als Text, deshalb eigener Klick-Kanal)
        self.tabelle.cellDoubleClicked.connect(self._zelle_doppelklick)
        kopf = self.tabelle.horizontalHeader()
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        for i, breite in enumerate(BREITEN):
            self.tabelle.setColumnWidth(i, breite)
        liegen.addWidget(self.tabelle, stretch=1)

        # Fortgeschritten: Inline-Bearbeitung unter der Liste
        self.bearbeiten = QWidget()
        b_liegen = QHBoxLayout(self.bearbeiten)
        b_liegen.setContentsMargins(0, 6, 0, 0)
        self.knopf_notiz = QPushButton("Notiz speichern")
        self.knopf_notiz.clicked.connect(self._notiz_speichern)
        self.knopf_tag_plus = QPushButton("+ Tag hinzufügen…")
        self.knopf_tag_plus.clicked.connect(self._tag_hinzufuegen)
        self.knopf_tag_minus = QPushButton("Tag entfernen")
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
            # Einfach: Bearbeitung nur per Doppelklick in die Zelle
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
            format_=self._filterwert(self.filter_format, "Format: alle"),
            herkunft=self._filterwert(self.filter_herkunft, "Herkunft: alle"),
            tag=self._filterwert(self.filter_tag, "Tag: alle"))
        self.tabelle.setRowCount(len(liste))
        thema = self.fenster.theme
        for zeile, eintrag in enumerate(liste):
            farbe_flags = None
            items = [eintrag.name, "", eintrag.format, eintrag.herkunft,
                     " ".join("#" + t for t in eintrag.tags), eintrag.notiz,
                     "✗ deaktiviert" if eintrag.deaktiviert else "✓ aktiv"]
            bild_pfad = self.katalog.bild_pfad(eintrag.schluessel)
            for spalte, text in enumerate(items):
                zelle = QTableWidgetItem(text)
                zelle.setData(0x0100, eintrag.schluessel)   # UserRole
                if spalte == SPALTE_BILD:      # Bild (nicht text-editierbar)
                    zelle.setFlags(
                        zelle.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    if bild_pfad:
                        zelle.setIcon(QIcon(QPixmap(str(bild_pfad))))
                    else:
                        zelle.setText("–")
                        zelle.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if spalte == SPALTE_HERKUNFT:  # Herkunfts-Badge einfärben
                    ist_native = text == "native"
                    zelle.setBackground(QColor(thema["native_bg" if ist_native
                                                  else "bridged_bg"]))
                    zelle.setForeground(QColor(
                        thema["gruen_text" if ist_native
                              else "bridged_tx"]))
                if spalte == SPALTE_STATUS and eintrag.deaktiviert:
                    zelle.setForeground(QColor(thema["rot"]))
                self.tabelle.setItem(zeile, spalte, zelle)
        self.zaehler.setText(
            f"{len(liste)} von {len(self.katalog.eintraege)} Einträgen · "
            "Herkunft: „native“ = direkt unter Linux lauffähig · "
            "„gebridgt (Wine)“ = über yabridge eingebunden")

    def _tags_aktualisieren(self):
        aktuell = self.filter_tag.currentText()
        self.filter_tag.blockSignals(True)
        self.filter_tag.clear()
        self.filter_tag.addItem("Tag: alle")
        for tag in self.katalog.alle_tags():
            self.filter_tag.addItem(tag)
        index = self.filter_tag.findText(aktuell)
        self.filter_tag.setCurrentIndex(max(0, index))
        self.filter_tag.blockSignals(False)

    @staticmethod
    def _filterwert(combo: QComboBox, alles: str) -> str:
        text = combo.currentText()
        return "alle" if text == alles else text

    def _schluessel(self, zeile: int) -> str | None:
        zelle = self.tabelle.item(zeile, 0)
        return zelle.data(0x0100) if zelle else None

    def _zelle_doppelklick(self, zeile: int, spalte: int):
        """Doppelklick-Sonderfälle: Bild-Spalte öffnet den Auswahl-Dialog."""
        if spalte != SPALTE_BILD:
            return
        schluessel = self._schluessel(zeile)
        if not schluessel:
            return
        datei, _ = QFileDialog.getOpenFileName(
            self, "Plugin-Bild wählen (72×72, PNG oder JPG)", "",
            "Bilder (*.png *.jpg *.jpeg)")
        if not datei:
            return
        fehler = self.katalog.bild_setzen(schluessel, Path(datei))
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
        if spalte == SPALTE_NOTIZ:             # Notizen-Spalte
            self.katalog.notiz_setzen(schluessel, text)
        else:                               # Tags-Spalte: kommasepariert
            tags = [t.strip().lstrip("#") for t in text.split(",") if t.strip()]
            self.katalog.eintraege[schluessel].tags = tags
            self.katalog.speichern()
            # Zelle kanonisch neu darstellen (mit „#“) und die
            # Tag-Filterliste (Werkzeugleiste) sofort aktualisieren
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
        QMessageBox.information(self, "vstCAT+",
                                "Notiz gespeichert (GUI-eigene Datendatei).")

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
            self, "Katalogdaten exportieren", "vstcatplus-katalog.json",
            "JSON (*.json)")
        if datei:
            self.katalog.exportieren(datei)
            QMessageBox.information(self, "vstCAT+",
                                    f"Katalogdaten nach {datei} exportiert.")

    def _import(self):
        datei, _ = QFileDialog.getOpenFileName(
            self, "Katalogdaten importieren", "", "JSON (*.json)")
        if datei:
            anzahl = self.katalog.importieren(datei)
            QMessageBox.information(
                self, "vstCAT+",
                f"{anzahl} Einträge gelesen; Notizen/Tags zu bekannten "
                "Plugins übernommen.")
            self.aktualisieren()


class QInputDialogHelfer:
    @staticmethod
    def getTag(elter):
        from PyQt6.QtWidgets import QInputDialog
        return QInputDialog.getText(elter, "vstCAT+",
                                    "Tag hinzufügen (ohne „#“):")
