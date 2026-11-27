# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Yabridge-Reiter (ehemals "Verwaltung"): links Quelle, rechts Ziel, Mitte Aktionszone.

Commander-Prinzip nach Dirks Vorgabe: Modus „Einfach“ zeigt nur den
Alltags-Workflow (Quelle wählen → Einbinden & synchronisieren), Modus
„Fortgeschritten“ zusätzlich Einzelschritte (add/rm/sync), Sync-Optionen,
Entfernen beiderseits (Blacklist + „--prune“ bzw. Quell-Abmeldung).
Die Installation der Windows-Plugins obliegt dem User (Festlegung
25.11.2026): das GUI wählt nur das Verzeichnis, in das der User das
Plugin installiert hat – kein Installer-Start, keine Wine-Konfiguration.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QSplitter, QVBoxLayout,
    QWidget,
)

from ..core.yabridge import (
    ZIEL_VERZEICHNISSE, YabridgeError, quelle_scannen, quelle_warnungen,
    ziel_scannen,
)
from . import theme as themen_modul


class VerwaltungsReiter(QWidget):
    def __init__(self, fenster):
        super().__init__()
        self.fenster = fenster
        self.einstellungen = fenster.einstellungen
        self.quelle: Path | None = None
        self._aufbauen()

    # ------------------------------------------------------------------
    def _aufbauen(self):
        liegen = QVBoxLayout(self)
        liegen.setContentsMargins(8, 8, 8, 8)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        # ------------------------- QUELLE (links) ---------------------
        quelle = QWidget()
        q_liegen = QVBoxLayout(quelle)
        q_liegen.setContentsMargins(0, 0, 0, 0)
        q_liegen.addWidget(QLabel("<b>Quelle (Windows-Seite)</b>"))
        pfad_zeile = QHBoxLayout()
        self.eingabe_quelle = QLineEdit()
        self.eingabe_quelle.setPlaceholderText(
            "z. B. Ordner mit den .dll-/.vst3-Dateien des Plugins")
        pfad_zeile.addWidget(self.eingabe_quelle, stretch=1)
        knopf_quelle_waehlen = QPushButton("Verzeichnis wählen…")
        knopf_quelle_waehlen.clicked.connect(self._ordner_waehlen)
        pfad_zeile.addWidget(knopf_quelle_waehlen)
        q_liegen.addLayout(pfad_zeile)
        self.quelle_liste = QListWidget()
        self.quelle_liste.itemDoubleClicked.connect(self._quelle_waehlen)
        self.quelle_liste.itemSelectionChanged.connect(self._knopfstatus)
        q_liegen.addWidget(self.quelle_liste, stretch=1)
        self.quelle_info = QLabel("Quelle noch nicht gewählt.", 
                                  wordWrap=True, objectName="quellInfo")
        self.quelle_info.setProperty("class", "muted")
        q_liegen.addWidget(self.quelle_info)
        self.knopf_quelle_entfernen = QPushButton(
            "Quellverzeichnis abmelden (rm)")
        self.knopf_quelle_entfernen.clicked.connect(self._quelle_abmelden)
        self.knopf_quelle_entfernen.setVisible(False)
        q_liegen.addWidget(self.knopf_quelle_entfernen)

        # ------------------------- ZIEL (rechts) -----------------------
        ziel = QWidget()
        z_liegen = QVBoxLayout(ziel)
        z_liegen.setContentsMargins(0, 0, 0, 0)
        z_liegen.addWidget(QLabel("<b>Ziel (yabridge-Ablage)</b>"))
        self.ziel_info = QLabel("", wordWrap=True)
        z_liegen.addWidget(self.ziel_info)
        self.ziel_liste = QListWidget()
        self.ziel_liste.itemSelectionChanged.connect(self._knopfstatus)
        z_liegen.addWidget(self.ziel_liste, stretch=1)
        self.knopf_ziel_entfernen = QPushButton(
            "Auswahl deaktivieren (Blacklist)")
        self.knopf_ziel_entfernen.clicked.connect(self._ziel_entfernen)
        z_liegen.addWidget(self.knopf_ziel_entfernen)

        # --------------------- AKTIONEN (Mitte) ------------------------
        mitte = QWidget()
        m_liegen = QVBoxLayout(mitte)
        m_liegen.setContentsMargins(6, 0, 6, 0)
        m_liegen.addStretch(1)
        self.knopf_automatik = QPushButton("Einbinden &\nsynchronisieren",
                                           objectName="aktionGross")
        self.knopf_automatik.clicked.connect(self._automatik)
        m_liegen.addWidget(self.knopf_automatik)

        # Fortgeschritten: Einzelschritte + Optionen (direkt unter dem
        # großen Button; ohne internen Stretch, damit die MITTE-Gruppe
        # als Ganzes vertikal zentriert bleibt)
        self.knoepfe_einzelschritt = QWidget()
        e_liegen = QVBoxLayout(self.knoepfe_einzelschritt)
        e_liegen.setContentsMargins(0, 8, 0, 0)
        knopf_add = QPushButton("Quelle registrieren (add)")
        knopf_add.clicked.connect(lambda: self._einzelschritt("add"))
        knopf_sync = QPushButton("1. sync (verlinken)")
        knopf_sync.clicked.connect(lambda: self._einzelschritt("sync"))
        e_liegen.addWidget(knopf_add)
        e_liegen.addWidget(knopf_sync)
        self.opt_prune = QCheckBox("--prune (entfernte Quellen aufräumen)")
        self.opt_verbose = QCheckBox("--verbose")
        self.opt_force = QCheckBox("--force")
        self.opt_no_verify = QCheckBox("--no-verify")
        e_liegen.addWidget(self.opt_prune)
        e_liegen.addWidget(self.opt_verbose)
        e_liegen.addWidget(self.opt_force)
        e_liegen.addWidget(self.opt_no_verify)
        m_liegen.addWidget(self.knoepfe_einzelschritt)
        m_liegen.addStretch(1)

        splitter.addWidget(quelle)
        splitter.addWidget(mitte)
        splitter.addWidget(ziel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setStretchFactor(2, 1)
        splitter.setSizes([600, 80, 600])
        liegen.addWidget(splitter)
        self._ziel_aktualisieren()
        self._knopfstatus()

    # ------------------------------------------------------------------
    def modus_setzen(self, modus: str):
        fortgeschritten = modus == "fortgeschritten"
        self.knoepfe_einzelschritt.setVisible(fortgeschritten)
        # Im Einfach-Modus nicht advertised, sondern sinnvoll belegt:
        self.knopf_ziel_entfernen.setVisible(True)   # Entfernen: beide Modi
        self.knopf_automatik.setText(
            "Einbinden &\nsynchronisieren\n(add + sync)")

    def _ordner_waehlen(self):
        ordner = QFileDialog.getExistingDirectory(
            self, "Verzeichnis des Windows-Plugins wählen",
            str(Path.home()))
        if ordner:
            self.quelle = Path(ordner)
            self.eingabe_quelle.setText(str(self.quelle))
            self._quelle_aktualisieren()

    def _quelle_waehlen(self, item):
        # Doppelklick: übergeordnetes Verzeichnis der Datei als Quelle setzen
        pfad = Path(item.data(Qt.ItemDataRole.UserRole)).parent
        self.quelle = pfad
        self.eingabe_quelle.setText(str(pfad))
        self._quelle_aktualisieren()

    def _quelle_aktualisieren(self):
        self.quelle_liste.clear()
        if not self.quelle:
            return
        treffer = quelle_scannen(self.quelle)
        risiko = quelle_warnungen(self.quelle)
        hinweis = ("\n⚠ RISIKO: siehe Warnung vor dem Einbinden!"
                   if risiko else "")
        self.quelle_info.setText(
            f"Quell-Verzeichnis: {self.quelle} · {len(treffer)} Plugins gefunden"
            + hinweis)
        for e in treffer:
            eintrag = QListWidgetItem(f"{e.name} · {e.format} · {e.bits}")
            eintrag.setData(Qt.ItemDataRole.UserRole, str(e.pfad))
            self.quelle_liste.addItem(eintrag)
        if not treffer:
            self.quelle_info.setText(
                "Quell-Verzeichnis enthält keine Windows-Plugins "
                "(erkannt: .dll, .vst3 – einzeln oder als Bundle-Ordner –, "
                ".clap-win).\nTipp: bei VST3 genügt es, den Ordner DIREKT "
                "über dem Plugin (oder das .vst3-Bundle selbst) zu wählen.")
        self._knopfstatus()

    def _ziel_aktualisieren(self):
        self.ziel_liste.clear()
        eintraege = ziel_scannen()
        self.ziel_info.setText(
            " · ".join(f"{fmt}: {pfad}" for fmt, pfad in
                       ZIEL_VERZEICHNISSE.items()))
        for e in eintraege:
            status = "✓ verlinkt" if e['verlinkt'] else "–"
            eintrag = QListWidgetItem(
                f"{e['name']} · {e['format']} · {status}")
            eintrag.setData(Qt.ItemDataRole.UserRole, e['pfad'])
            self.ziel_liste.addItem(eintrag)
        self._knopfstatus()

    def _knopfstatus(self):
        hat_quelle = self.quelle is not None
        self.knopf_automatik.setEnabled(hat_quelle)
        self.knopf_quelle_entfernen.setEnabled(hat_quelle)
        self.knopf_ziel_entfernen.setEnabled(
            bool(self.ziel_liste.currentItem()))

    # ------------------------------------------------------------------
    # Aktionen: alle laufen über YabridgeCtl (nie direkt aufs Dateisystem)
    def _quelle_erlaubt(self) -> bool:
        """Rekurs-Schutz (Lehre aus dem yabridge/yabridge-Vorfall):
        gefährliche Quell-Lagen nur nach ausdrücklicher Bestätigung."""
        from pathlib import Path as _P
        warnungen = quelle_warnungen(_P(str(self.quelle)))
        if not warnungen:
            return True
        from .dialoge import frage
        text = ("⚠ WARNUNG – diese Quelle ist gefährlich:\n\n"
                + "\n\n".join("- " + w for w in warnungen)
                + "\n\nWirklich fortfahren?")
        return frage(self, "vstCAT+", text, standard_nein=True)

    def _automatik(self):
        if not self.quelle:
            return
        if not self._quelle_erlaubt():
            self.fenster.log_reiter.buch.warnung(
                f"Abgebrochen: riskante Quelle {self.quelle}.")
            return
        self._ausfuehren(
            lambda ctl: ctl.einbinden_und_synchronisieren(
                self.quelle,
                prune=self.opt_prune.isChecked() or False,
                verbose=self.opt_verbose.isChecked() or False))
        self._ziel_aktualisieren()

    def _einzelschritt(self, welcher: str):
        ctl = self.fenster.ctl
        try:
            if welcher == "add" and self.quelle:
                if not self._quelle_erlaubt():
                    self.fenster.log_reiter.buch.warnung(
                        f"Abgebrochen: riskante Quelle {self.quelle}.")
                    return
                ergebnis = ctl.add(self.quelle)
            else:
                ergebnis = ctl.sync(
                    prune=self.opt_prune.isChecked(),
                    verbose=self.opt_verbose.isChecked(),
                    force=self.opt_force.isChecked(),
                    no_verify=self.opt_no_verify.isChecked())
        except YabridgeError as fehler:
            self._melde(str(fehler), "warning")
            return
        self.fenster.log_reiter.buch.verarbeite_aufruf(ergebnis)
        self._melde("yabridgectl beendet.", "ok" if ergebnis.ok else "warn")
        self._ziel_aktualisieren()

    def _ausfuehren(self, funktion):
        ctl = self.fenster.ctl
        try:
            ergebnisse = funktion(ctl)
        except YabridgeError as fehler:
            self._melde(str(fehler), "warning")
            return
        for e in ergebnisse:
            self.fenster.log_reiter.buch.verarbeite_aufruf(e)

    def _quelle_abmelden(self):
        """Quellverzeichnis aus der Registrierung nehmen ('rm').

        Bewusst OHNE automatisches 'sync --prune': prune entfernt
        verwaiste Dateien global in den yabridge-Ablagen; das gehört
        hinter eine eigene, klar benannte Aktion (fortgeschrittener
        Modus, Checkbox --prune beim sync), nicht hinter rm.
        """
        if not self.quelle:
            return
        from .dialoge import frage
        antwort = frage(
            self, "vstCAT+",
            f"Quellverzeichnis abmelden?\n\n"
            f"  yabridgectl rm \"{self.quelle}\"\n\n"
            "Bestehende Verlinkungen bleiben zunächst bestehen; sie "
            "werden erst beim nächsten sync entfernt bzw. mit der "
            "Option --prune aufgeräumt.")
        if not antwort:
            return
        self._ausfuehren(lambda ctl: [ctl.rm(self.quelle)])
        self._ziel_aktualisieren()

    def _ziel_entfernen(self):
        """Deaktiviert EIN Plugin gezielt: 'blacklist add <Pfad>' + 'sync'.

        Kein globales 'sync --prune' mehr: prune entfernt verwaiste
        Dateien in ALLEN yabridge-Ablagen und ist dafür da, nach 'rm'
        einer Quelle aufzuräumen – nie als Nebenwirkung eines
        Einzel-Buttons. (Lehre aus dem airwindows-Vorfall, 23.11.2026.)
        """
        eintrag = self.ziel_liste.currentItem()
        if not eintrag:
            return
        pfad = eintrag.data(Qt.ItemDataRole.UserRole) or ""
        name = eintrag.text().split(" · ")[0]
        from .dialoge import frage
        antwort = frage(
            self, "vstCAT+",
            f"„{name}“ deaktivieren?\n\n"
            f"Ausgeführt wird genau:\n"
            f"  yabridgectl blacklist add \"{pfad}\"\n"
            f"  yabridgectl sync\n\n"
            "Der Blacklist-Eintrag selbst löscht nichts; das folgende "
            "sync entfernt nur den Link DIESES Plugins. Andere "
            "Plugins und native Installationen bleiben unberührt.")
        if not antwort:
            return
        ctl = self.fenster.ctl
        try:
            ergebnis1 = ctl.blacklist_add(pfad)
            ergebnis2 = ctl.sync()
        except YabridgeError as fehler:
            self._melde(str(fehler), "warning")
            return
        self.fenster.log_reiter.buch.verarbeite_aufruf(ergebnis1)
        self.fenster.log_reiter.buch.verarbeite_aufruf(ergebnis2)
        if not (ergebnis1.ok and ergebnis2.ok):
            self._melde("Deaktivieren schlug fehl – Details im Reiter Log.",
                        "warning")
        self._ziel_aktualisieren()

    def _melde(self, text: str, art: str = "information"):
        wert = {"information": QMessageBox.Icon.Information,
                "warning": QMessageBox.Icon.Warning,
                "ok": QMessageBox.Icon.Information,
                "warn": QMessageBox.Icon.Warning}[art]
        QMessageBox(wert, "vstCAT+", text,
                    QMessageBox.StandardButton.Ok, self).exec()
