# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Log-Reiter: Einfach = Klartext-Meldungen, Fortgeschritten = Zusätzlich
Roh-Ausgabe mit Zeitstempel, Suche, Level-/Quelle-Filter, Auto-Scroll
und Export als Textdatei."""
from __future__ import annotations

from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

from ..core.logbuch import (
    LEVEL_ERR, LEVEL_INFO, LEVEL_OK, LEVEL_WARN, LogBuch,
)
from . import theme as themen_modul

_LEVEL_BILDER = {
    LEVEL_OK: "✓", LEVEL_INFO: "i", LEVEL_WARN: "⚠", LEVEL_ERR: "✗",
}


class LogReiter(QWidget):
    def __init__(self, fenster):
        super().__init__()
        self.fenster = fenster
        self.buch = LogBuch()
        # Sitzungs-Marker im fortlaufenden Log (27.11.2026):
        # macht Sitzungsgrenzen beim Rueckblick erkennbar.
        self.buch.info("Sitzung gestartet (vstCAT+).")
        self.buch.abonnieren(self._neue_meldung)
        self._zeilen: list[tuple[str, QListWidgetItem]] = []
        self._aufbauen()
        # Fortlaufendes Log (Bug-Report Dirk 27.11.2026): Die beim
        # Start GELADENEN Eintraege muessen einmal in die Liste
        # gerendert werden – der Abonnent sieht nur NEUE Meldungen,
        # der Altbestand blieb bisher unsichtbar (Log "leer" nach
        # Neustart, obwohl die Datei voll war). Chronologisches
        # Einsortieren oben (insertItem(0)) stellt automatisch die
        # NEUESTE Meldung an die Spitze.
        for meldung in list(self.buch.eintraege):
            self._neue_meldung(meldung)
        self.modus_setzen(fenster.modus)
        self.buch.info("Willkommen im vstCAT+. Aktionen im "
                       "Yabridge-Reiter erscheinen hier im Klartext.")

    def _aufbauen(self):
        liegen = QVBoxLayout(self)
        liegen.setContentsMargins(8, 8, 8, 8)

        werkzeug = QHBoxLayout()
        self.suche = QLineEdit()
        self.suche.setPlaceholderText("Suche im Log …")
        self.suche.textChanged.connect(self._filtern)
        self.filter_level = QComboBox()
        self.filter_level.addItems(["Level: alle", "info", "ok", "warn", "err"])
        self.filter_level.currentIndexChanged.connect(self._filtern)
        self.filter_quelle = QComboBox()
        self.filter_quelle.addItems(["Quelle: alle", "gui", "yabridgectl"])
        self.filter_quelle.currentIndexChanged.connect(self._filtern)
        self.auto_scroll = QCheckBox("Auto-Scroll")
        self.auto_scroll.setChecked(True)
        self.knopf_export = QPushButton("Log exportieren…")
        self.knopf_export.clicked.connect(self._export)
        self.zaehler = QLabel("")
        for w in (self.suche, self.filter_level, self.filter_quelle,
                  self.auto_scroll, self.knopf_export, self.zaehler):
            pass
        werkzeug.addWidget(self.suche, stretch=1)
        werkzeug.addWidget(self.filter_level)
        werkzeug.addWidget(self.filter_quelle)
        werkzeug.addWidget(self.auto_scroll)
        werkzeug.addWidget(self.knopf_export)
        liegen.addLayout(werkzeug)

        self.liste = QListWidget()
        self.liste.setWordWrap(True)
        monospace = QFont("Monospace")
        monospace.setStyleHint(QFont.StyleHint.Monospace)
        self.liste.setFont(monospace)
        liegen.addWidget(self.liste, stretch=1)

        # Fortgeschritten-Elemente: Filter + Export; Einfach reicht Anzeige
        self.hinweis = QLabel(
            "Einfach-Modus: Klartext-Meldungen. Vollständige "
            "yabridgectl-Ausgabe und Filter im Modus „Fortgeschritten“.")
        self.hinweis.setProperty("class", "muted")
        liegen.addWidget(self.hinweis)

    def modus_setzen(self, modus: str):
        fortgeschritten = modus == "fortgeschritten"
        for w in (self.filter_level, self.filter_quelle, self.suche,
                  self.auto_scroll, self.knopf_export):
            w.setVisible(fortgeschritten)
        self.hinweis.setVisible(modus == "einfach")
        self._filtern()

    # ------------------------------------------------------------------
    def _neue_meldung(self, meldung):
        thema = self.fenster.theme
        text = (f"{meldung.zeitstempel}  {_LEVEL_BILDER.get(meldung.level, 'i')}  "
                + meldung.text)
        if self.fenster.modus == "fortgeschritten" and meldung.roh:
            text += f"\n    {meldung.roh.replace(chr(10), chr(10) + '    ')}"
        eintrag = QListWidgetItem(text)
        farbe = {LEVEL_OK: thema["gruen_text"], LEVEL_WARN: thema["bridged_tx"],
                 LEVEL_ERR: thema["rot"]}.get(meldung.level, thema["text_grau"])
        eintrag.setForeground(QColor(farbe))
        self._zeilen.append((meldung, eintrag))
        # Neueste ZUERST (Dirks Wunsch 27.11.2026): neue Meldung
        # oben einsortieren – zu aelteren Eintraegen wird nach
        # unten gescrollt, wenn das Log sich fuellt.
        self.liste.insertItem(0, eintrag)
        if self.auto_scroll.isChecked() and self.auto_scroll.isVisible():
            self.liste.scrollToTop()
        self._zaehler_aktualisieren()

    def _filtern(self):
        suche = self.suche.text() if self.suche.isVisible() else ""
        level = self.filter_level.currentText().split(": ")[-1] \
            if self.filter_level.isVisible() else "alle"
        quelle = self.filter_quelle.currentText().split(": ")[-1] \
            if self.filter_quelle.isVisible() else "alle"
        if self.suche.isVisible() and not suche.strip():
            suche = ""
        treffer_ids = {id(m) for m in self.buch.gefiltert(suche, level, quelle)}
        for meldung, eintrag in self._zeilen:
            eintrag.setHidden(id(meldung) not in treffer_ids)
        self._zaehler_aktualisieren()

    def _zaehler_aktualisieren(self):
        sichtbar = sum(1 for _, e in self._zeilen if not e.isHidden())
        self.zaehler.setText(f"{sichtbar} Zeilen")

    def _export(self):
        datei, _ = QFileDialog.getSaveFileName(
            self, "Log exportieren", "vstcatplus-log.txt",
            "Textdatei (*.txt)")
        if datei:
            anzahl = self.buch.exportieren(datei)
            self.buch.info(f"{anzahl} Log-Zeilen nach {datei} exportiert.")
