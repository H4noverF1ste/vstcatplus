# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Log tab: Simple = plain-text messages, Advanced = additionally
raw output with timestamps, search, level/source filters, auto-scroll
and export as a text file."""
from __future__ import annotations

from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

from ..core.i18n import t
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
        # Session marker in the continuous log (2026-11-27):
        # makes session boundaries visible when looking back.
        self.buch.info(t("Session started (vstCAT+)."))
        self.buch.abonnieren(self._neue_meldung)
        self._zeilen: list[tuple[str, QListWidgetItem]] = []
        self._aufbauen()
        # Continuous log (Dirk's bug report 2026-11-27): the
        # Entries LOADED at startup must be rendered into the
        # list once - the subscriber only sees NEW messages,
        # the loaded stock stayed invisible so far (log "empty"
        # after restart although the file was full). Chronological
        # insertion at the top (insertItem(0)) automatically puts
        # the NEWEST message first.
        for meldung in list(self.buch.eintraege):
            self._neue_meldung(meldung)
        self.modus_setzen(fenster.modus)
        self.buch.info(t("Welcome to vstCAT+. Actions in the "
                       "Yabridge tab appear here in plain text."))

    def _aufbauen(self):
        liegen = QVBoxLayout(self)
        liegen.setContentsMargins(8, 8, 8, 8)

        werkzeug = QHBoxLayout()
        self.suche = QLineEdit()
        self.suche.setPlaceholderText(t("Search in log …"))
        self.suche.textChanged.connect(self._filtern)
        self.filter_level = QComboBox()
        self.filter_level.addItems([t("Level: all"), "info", "ok", "warn", "err"])
        self.filter_level.currentIndexChanged.connect(self._filtern)
        self.filter_quelle = QComboBox()
        self.filter_quelle.addItems([t("Source: all"), "gui", "yabridgectl"])
        self.filter_quelle.currentIndexChanged.connect(self._filtern)
        self.auto_scroll = QCheckBox(t("Auto-scroll"))
        self.auto_scroll.setChecked(True)
        self.knopf_export = QPushButton(t("Export log…"))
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

        # Advanced elements: filters + export; Simple keeps just the view
        self.hinweis = QLabel(
            t('Simple mode: plain-text messages. Full yabridgectl '
              'output and filters in mode "Advanced".'))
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
        # Newest FIRST (Dirk's request 2026-11-27): new message
        # at the top - scroll down to reach older
        # entries as the log fills up.
        self.liste.insertItem(0, eintrag)
        if self.auto_scroll.isChecked() and self.auto_scroll.isVisible():
            self.liste.scrollToTop()
        self._zaehler_aktualisieren()

    def _filtern(self):
        suche = self.suche.text() if self.suche.isVisible() else ""
        level = (self.filter_level.currentText().split(": ")[-1]
                 if self.filter_level.isVisible() else "all")
        if level == t("all"):
            level = "all"
        quelle = (self.filter_quelle.currentText().split(": ")[-1]
                  if self.filter_quelle.isVisible() else "all")
        if quelle == t("all"):
            quelle = "all"
        if self.suche.isVisible() and not suche.strip():
            suche = ""
        treffer_ids = {id(m) for m in self.buch.gefiltert(suche, level, quelle)}
        for meldung, eintrag in self._zeilen:
            eintrag.setHidden(id(meldung) not in treffer_ids)
        self._zaehler_aktualisieren()

    def _zaehler_aktualisieren(self):
        sichtbar = sum(1 for _, e in self._zeilen if not e.isHidden())
        self.zaehler.setText(f"{sichtbar} {t('lines')}")

    def _export(self):
        datei, _ = QFileDialog.getSaveFileName(
            self, t("Export log"), "vstcatplus-log.txt",
            t("Text file (*.txt)"))
        if datei:
            anzahl = self.buch.exportieren(datei)
            self.buch.info(t("{anzahl} log lines exported to {datei}.")
                          .format(anzahl=anzahl, datei=datei))
