# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Yabridge tab (formerly "Verwaltung"): source on the left, target on
the right, action zone in the middle.

Commander principle per Dirk's rule: mode "Simple" shows only the
everyday workflow (pick source, embed & sync), mode "Advanced"
additionally single steps (add/rm/sync), sync options, removal on
both sides (blacklist + "--prune" or source unregistration).
Installing Windows plugins is the user's job (decision 2026-11-25):
the GUI only picks the directory into which the user installed the
plugin - no installer launch, no Wine configuration.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QSplitter, QVBoxLayout,
    QWidget,
)

from ..core.i18n import t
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

        # ------------------------- SOURCE (left) ---------------------
        quelle = QWidget()
        q_liegen = QVBoxLayout(quelle)
        q_liegen.setContentsMargins(0, 0, 0, 0)
        q_liegen.addWidget(QLabel(t("<b>Source (Windows side)</b>")))
        pfad_zeile = QHBoxLayout()
        self.eingabe_quelle = QLineEdit()
        self.eingabe_quelle.setPlaceholderText(
            t("e.g. folder with the plugin's .dll/.vst3 files"))
        pfad_zeile.addWidget(self.eingabe_quelle, stretch=1)
        knopf_quelle_waehlen = QPushButton(t("Choose directory…"))
        knopf_quelle_waehlen.clicked.connect(self._ordner_waehlen)
        pfad_zeile.addWidget(knopf_quelle_waehlen)
        q_liegen.addLayout(pfad_zeile)
        self.quelle_liste = QListWidget()
        self.quelle_liste.itemDoubleClicked.connect(self._quelle_waehlen)
        self.quelle_liste.itemSelectionChanged.connect(self._knopfstatus)
        q_liegen.addWidget(self.quelle_liste, stretch=1)
        self.quelle_info = QLabel(t("Source not chosen yet."), 
                                  wordWrap=True, objectName="quellInfo")
        self.quelle_info.setProperty("class", "muted")
        q_liegen.addWidget(self.quelle_info)
        self.knopf_quelle_entfernen = QPushButton(
            t("Unregister source directory (rm)"))
        self.knopf_quelle_entfernen.clicked.connect(self._quelle_abmelden)
        self.knopf_quelle_entfernen.setVisible(False)
        q_liegen.addWidget(self.knopf_quelle_entfernen)

        # ------------------------- TARGET (right) ----------------------
        ziel = QWidget()
        z_liegen = QVBoxLayout(ziel)
        z_liegen.setContentsMargins(0, 0, 0, 0)
        z_liegen.addWidget(QLabel(t("<b>Target (yabridge location)</b>")))
        self.ziel_info = QLabel("", wordWrap=True)
        z_liegen.addWidget(self.ziel_info)
        self.ziel_liste = QListWidget()
        self.ziel_liste.itemSelectionChanged.connect(self._knopfstatus)
        z_liegen.addWidget(self.ziel_liste, stretch=1)
        self.knopf_ziel_entfernen = QPushButton(
            t("Deactivate selection (blacklist)"))
        self.knopf_ziel_entfernen.clicked.connect(self._ziel_entfernen)
        z_liegen.addWidget(self.knopf_ziel_entfernen)

        # --------------------- ACTIONS (middle) -----------------------
        mitte = QWidget()
        m_liegen = QVBoxLayout(mitte)
        m_liegen.setContentsMargins(6, 0, 6, 0)
        m_liegen.addStretch(1)
        self.knopf_automatik = QPushButton(t("Embed &\nsynchronize"),
                                           objectName="aktionGross")
        self.knopf_automatik.clicked.connect(self._automatik)
        m_liegen.addWidget(self.knopf_automatik)

        # Advanced: single steps + options (directly below the
        # big button; no internal stretch so the CENTER group
        # stays vertically centered as a whole)
        self.knoepfe_einzelschritt = QWidget()
        e_liegen = QVBoxLayout(self.knoepfe_einzelschritt)
        e_liegen.setContentsMargins(0, 8, 0, 0)
        knopf_add = QPushButton(t("Register source (add)"))
        knopf_add.clicked.connect(lambda: self._einzelschritt("add"))
        knopf_sync = QPushButton(t("1. sync (link)"))
        knopf_sync.clicked.connect(lambda: self._einzelschritt("sync"))
        e_liegen.addWidget(knopf_add)
        e_liegen.addWidget(knopf_sync)
        self.opt_prune = QCheckBox(t("--prune (clean up removed sources)"))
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
        # Not advertised in Simple mode, but usefully populated:
        self.knopf_ziel_entfernen.setVisible(True)   # removal: both modes
        self.knopf_automatik.setText(
            t("Embed &\nsynchronize\n(add + sync)"))

    def _ordner_waehlen(self):
        ordner = QFileDialog.getExistingDirectory(
            self, t("Choose the Windows plugin's directory"),
            str(Path.home()))
        if ordner:
            self.quelle = Path(ordner)
            self.eingabe_quelle.setText(str(self.quelle))
            self._quelle_aktualisieren()

    def _quelle_waehlen(self, item):
        # double-click: set the file's parent directory as source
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
        hinweis = (t("\n⚠ RISK: see the warning before embedding!")
                   if risiko else "")
        self.quelle_info.setText(
            t("Source directory: {quelle} · {anzahl} plugins found")
              .format(quelle=self.quelle, anzahl=len(treffer))
            + hinweis)
        for e in treffer:
            eintrag = QListWidgetItem(f"{e.name} · {e.format} · {e.bits}")
            eintrag.setData(Qt.ItemDataRole.UserRole, str(e.pfad))
            self.quelle_liste.addItem(eintrag)
        if not treffer:
            self.quelle_info.setText(
                t("The source directory contains no Windows plugins "
                  "(recognized: .dll, .vst3 - individually or as bundle "
                  "folder -, .clap-win).\nTip: for VST3 it suffices to "
                  "choose the folder DIRECTLY above the plugin (or the "
                  ".vst3 bundle itself)."))
        self._knopfstatus()

    def _ziel_aktualisieren(self):
        self.ziel_liste.clear()
        eintraege = ziel_scannen()
        self.ziel_info.setText(
            " · ".join(f"{fmt}: {pfad}" for fmt, pfad in
                       ZIEL_VERZEICHNISSE.items()))
        for e in eintraege:
            status = t("✓ linked") if e['verlinkt'] else "–"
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
    # Actions: all go through YabridgeCtl (never touch the filesystem directly)
    def _quelle_erlaubt(self) -> bool:
        """Recursion guard (lesson from the yabridge/yabridge incident):
        risky source locations only after explicit confirmation."""
        from pathlib import Path as _P
        warnungen = quelle_warnungen(_P(str(self.quelle)))
        if not warnungen:
            return True
        from .dialoge import frage
        text = (t("⚠ WARNING - this source is dangerous:\n\n")
                + "\n\n".join("- " + w for w in warnungen)
                + t("\n\nReally continue?"))
        return frage(self, "vstCAT+", text, standard_nein=True)

    def _automatik(self):
        if not self.quelle:
            return
        if not self._quelle_erlaubt():
            self.fenster.log_reiter.buch.warnung(
                t("Aborted: risky source {quelle}.")
                  .format(quelle=self.quelle))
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
                        t("Aborted: risky source {quelle}.")
                          .format(quelle=self.quelle))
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
        self._melde(t("yabridgectl finished."), "ok" if ergebnis.ok else "warn")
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
        """Remove a source directory from the registration ('rm').

        Deliberately WITHOUT automatic 'sync --prune': prune removes
        orphaned files globally in the yabridge locations; that belongs
        behind its own clearly named action (Advanced mode, --prune
        checkbox during sync), not behind rm.
        """
        if not self.quelle:
            return
        from .dialoge import frage
        antwort = frage(
            self, "vstCAT+",
            t("Unregister source directory?\n\n")
            + f"  yabridgectl rm \"{self.quelle}\"\n\n"
            + t("Existing links remain at first; they are only removed "
                "at the next sync or cleaned up with the --prune "
                "option."))
        if not antwort:
            return
        self._ausfuehren(lambda ctl: [ctl.rm(self.quelle)])
        self._ziel_aktualisieren()

    def _ziel_entfernen(self):
        """Deactivates ONE plugin specifically: 'blacklist add <path>' +
        'sync'.

        No more global 'sync --prune': prune removes orphaned files in
        ALL yabridge locations and is meant to clean up after 'rm' of a
        source - never as a side effect of a single button. (Lesson
        from the airwindows incident, 2026-11-23.)
        """
        eintrag = self.ziel_liste.currentItem()
        if not eintrag:
            return
        pfad = eintrag.data(Qt.ItemDataRole.UserRole) or ""
        name = eintrag.text().split(" · ")[0]
        from .dialoge import frage
        antwort = frage(
            self, "vstCAT+",
            t('Deactivate "{name}"?\n\n').format(name=name)
            + t("Executed exactly:\n")
            + f"  yabridgectl blacklist add \"{pfad}\"\n"
            + f"  yabridgectl sync\n\n"
            + t("The blacklist entry itself deletes nothing; the "
                "following sync only removes THIS plugin's link. Other "
                "plugins and native installations remain untouched."))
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
            self._melde(t("Deactivation failed - details in the Log tab."),
                        "warning")
        self._ziel_aktualisieren()

    def _melde(self, text: str, art: str = "information"):
        wert = {"information": QMessageBox.Icon.Information,
                "warning": QMessageBox.Icon.Warning,
                "ok": QMessageBox.Icon.Information,
                "warn": QMessageBox.Icon.Warning}[art]
        QMessageBox(wert, "vstCAT+", text,
                    QMessageBox.StandardButton.Ok, self).exec()
