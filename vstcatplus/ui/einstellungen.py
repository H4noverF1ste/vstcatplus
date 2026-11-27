# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Einstellungs-Reiter: Einfach = Darstellung, Katalogdaten, Status-
Übersicht; Fortgeschritten = zusätzlich Verhalten, Installation/Prüfung,
Systemgrenzen-Hinweis. Kein Wine-/Installer-Bezug (Festlegung 25.11.2026:
Die Installation der Windows-Plugins bleibt Usersache)."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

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

        # Ansicht: Darstellung (beide Modi)
        karte_ansicht = QGroupBox("Darstellung")
        a = QHBoxLayout(karte_ansicht)
        a.addWidget(QLabel("Motto:"))
        self.combo_theme = QComboBox()
        self.combo_theme.addItems(list(THEMEN))
        self.combo_theme.setCurrentText(self.fenster.einstellungen.aussehen)
        self.combo_theme.currentTextChanged.connect(self._theme_geaendert)
        a.addWidget(self.combo_theme)
        a.addWidget(QLabel("Standardmodus beim Start:"))
        self.combo_modus = QComboBox()
        self.combo_modus.addItems(list(MODI))
        self.combo_modus.setCurrentText(
            self.fenster.einstellungen.standard_modus)
        self.combo_modus.currentTextChanged.connect(self._modus_geaendert)
        a.addWidget(self.combo_modus)
        a.addStretch(1)
        liegen.addWidget(karte_ansicht)

        # Ansicht: Katalogdaten (beide Modi)
        karte_katalog = QGroupBox("Katalogdaten (Notizen & Tags)")
        k = QVBoxLayout(karte_katalog)
        self.label_datadatei = QLabel(
            "Katalog-Datendatei: "
            + (self.fenster.einstellungen.katalog_datadatei
               or str(Path.home() / ".local" / "share" / "vstcatplus"
                      / "katalog.json")))
        k.addWidget(self.label_datadatei)
        knopf_export = QPushButton("Jetzt exportieren…")
        knopf_export.clicked.connect(self._katalog_export)
        knopf_import = QPushButton("Aus Datei importieren…")
        knopf_import.clicked.connect(self._katalog_import)
        z_zeile = QHBoxLayout()
        z_zeile.addWidget(knopf_export)
        z_zeile.addWidget(knopf_import)
        z_zeile.addStretch(1)
        k.addLayout(z_zeile)
        k.addWidget(QLabel(
            "Zusätzliche Suchpfade für den Katalog (z. B. eigene "
            "Plugin-Sammlungen). Werden sofort mit durchsucht; "
            "Formats-Erkennung je Fund (.lv2-Ordner → LV2, .vst3 → VST3, "
            ".so → VST2, .clap → CLAP)."))
        self.liste_zusatzpfade = QListWidget()
        self._zusatzpfade_anzeigen()
        k.addWidget(self.liste_zusatzpfade)
        z_knoepfe = QHBoxLayout()
        knopf_pfad_plus = QPushButton("Pfad hinzufügen…")
        knopf_pfad_plus.clicked.connect(self._zusatzpfad_hinzufuegen)
        knopf_pfad_minus = QPushButton("Auswahl entfernen")
        knopf_pfad_minus.clicked.connect(self._zusatzpfad_entfernen)
        z_knoepfe.addWidget(knopf_pfad_plus)
        z_knoepfe.addWidget(knopf_pfad_minus)
        z_knoepfe.addStretch(1)
        k.addLayout(z_knoepfe)
        liegen.addWidget(karte_katalog)

        # Ansicht: Installations-Check (beide Modi, Zusammenfassung)
        karte_check = QGroupBox("Installations-Prüfung (läuft beim Start)")
        c = QVBoxLayout(karte_check)
        c.addWidget(QLabel(
            " Diese Prüfung läuft automatisch bei jedem Programmstart "
            "– hier nur die Zusammenfassung des letzten Laufs."))
        self.label_check = QLabel("noch nicht geprüft")
        self.label_check.setWordWrap(True)
        c.addWidget(self.label_check)
        self.knopf_aktualisieren = QPushButton(
            "Jetzt aktualisieren? – yabridge von GitHub laden…")
        self.knopf_aktualisieren.clicked.connect(self._jetzt_aktualisieren)
        self.knopf_aktualisieren.setVisible(False)
        c.addWidget(self.knopf_aktualisieren)
        liegen.addWidget(karte_check)
        self._check_text_setzen()

        # Fortgeschritten: Verhalten
        self.karte_verhalten = QGroupBox("Verhalten")
        v = QVBoxLayout(self.karte_verhalten)
        self.check_nachfragen = QCheckBox(
            "Nachfragen vor jedem yabridgectl-Lauf (nur Fortgeschritten-Modus)")
        self.check_nachfragen.setChecked(
            self.fenster.einstellungen.nachfragen_vor_lauf)
        self.check_nachfragen.toggled.connect(
            lambda an: self._speichern("nachfragen_vor_lauf", an))
        v.addWidget(QLabel(
            "Im Einfach-Modus wird nie nachgefragt (bewusst, 25.11.2026). "
            "Sicherheits-Rückfragen (riskante Quelle, Quell-Abmeldung, "
            "Blacklist) fragen in beiden Modi."))
        self.check_update = QCheckBox(
            "Update-Hinweis anzeigen (nur bei bestehender Internetverbindung)")
        self.check_update.setChecked(
            self.fenster.einstellungen.update_hinweis)
        self.check_update.toggled.connect(
            lambda an: self._speichern("update_hinweis", an))
        v.addWidget(self.check_nachfragen)
        v.addWidget(self.check_update)
        liegen.addWidget(self.karte_verhalten)

        # Fortgeschritten: Installation & Prüfung
        self.karte_installation = QGroupBox("Installation & Prüfung")
        i = QVBoxLayout(self.karte_installation)
        self.edit_pfad = QLabel(
            "yabridgectl-Pfad: "
            + (self.fenster.einstellungen.yabridgectl_pfad or "(automatisch)"))
        self.edit_pfad.setWordWrap(True)
        i.addWidget(self.edit_pfad)
        knopf_ordner = QPushButton(
            "Ordner für yabridgectl wählen… (bei PATH-unsichtbarer Installation)")
        knopf_ordner.clicked.connect(self._yabridgectl_ordner)
        i.addWidget(knopf_ordner)
        i.addWidget(QLabel(
            "Hinweis: Systemverzeichnisse (/usr, /usr/local, /opt) sind "
            "möglich, aber ~/.local/share/yabridge ist empfehlenswerter "
            "(Updates ohne Root, keine Konflikte mit der Paketverwaltung)."))
        liegen.addWidget(self.karte_installation)

        # Fortgeschritten: Grenzen
        self.label_grenze = QLabel(
            "Systemgrenze: nur yabridgectl-Aufrufe, yabridge-eigene Dateien "
            "und die GUI-eigene Katalog-Datendatei – nichts außerhalb des "
            "Benutzerkontos.")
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
        self._neu_starten_hinweis("Theme", "im nächsten Programmstart wirksam "
                                  "– oder jetzt neu starten.")

    def _modus_geaendert(self, text):
        self._speichern("standard_modus", text)

    def _neu_starten_hinweis(self, was: str, zusatz: str = ""):
        QMessageBox.information(self, "vstCAT+",
                                f"{was} gespeichert. {zusatz}")

    def _check_text_setzen(self):
        p = self.fenster.pruefung
        if not p:
            self.label_check.setText("Prüfung lief noch nicht.")
            return
        zeilen = [
            f"yabridge {p.version or '?'} – {'gefunden' if p.gefunden else 'NICHT gefunden'}"
            + (f" ({p.pfad})" if p.pfad else ""),
            f"Python 3 {p.python_version or 'unbekannt'}",
            f"Qt 6 {p.qt_version or 'nicht feststellbar (PyQt6 fehlt?)'}",
        ]
        if p.offline:
            zeilen.append("Online-Update-Prüfung nicht möglich (offline).")
        elif p.update_verfuegbar:
            zeilen.append(f"Update verfügbar: {p.aktuellste_version}")
        self.label_check.setText("\n".join(zeilen))
        # Button nur zeigen, wenn tatsächlich ein Update vorliegt
        self.knopf_aktualisieren.setVisible(bool(p.update_verfuegbar))

    def _jetzt_aktualisieren(self):
        """Update-Knopf: nutzt EXAKT den etablierten Installations-Ablauf
        (GitHub-Release, .tar.gz, Bestätigung vor jedem Download,
        Entpacken mit obersten-Ordner-Strippen nach
        ~/.local/share/yabridge – ohne Root). Nur bedingt sichtbar,
        wenn die Startprüfung ein Update gemeldet hat."""
        from ..main import installiere_von_github
        from .dialoge import frage
        p = self.fenster.pruefung
        if not p or not p.update_verfuegbar:
            return
        if not frage(self, "vstCAT+ – Update",
                     f"yabridge {p.aktuellste_version} herunterladen und "
                     "installieren?\n\n"
                     "Der Ablauf ist derselbe wie bei der Erst-Installation: "
                     "Download ausschließlich aus dem offiziellen GitHub-"
                     "Release (niemals über yabridge.org), Entpacken nach "
                     "~/.local/share/yabridge.",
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
            self, "yabridgectl-Binary wählen", str(Path.home()),
            "yabridgectl (yabridgectl)")
        if datei:
            self._speichern("yabridgectl_pfad", datei)
            self.edit_pfad.setText(f"yabridgectl-Binary: {datei}")
            ergebnis = pruefen(datei,
                               self.fenster.einstellungen.update_hinweis)
            self.fenster.pruefung = ergebnis
            self.fenster.ctl_erstellen()
            self._check_text_setzen()
            self.fenster._status_aktualisieren()

    def _katalog_export(self):
        datei, _ = QFileDialog.getSaveFileName(
            self, "Katalogdaten exportieren",
            "vstcatplus-katalog.json", "JSON (*.json)")
        if datei:
            self.fenster.katalog_reiter.katalog.exportieren(datei)

    def _katalog_import(self):
        datei, _ = QFileDialog.getOpenFileName(
            self, "Katalogdaten importieren", "", "JSON (*.json)")
        if datei:
            self.fenster.katalog_reiter.katalog.importieren(datei)
            self.fenster.katalog_reiter.aktualisieren()

    # -- Katalog-Zusatzpfade -------------------------------------------
    def _zusatzpfade_anzeigen(self):
        self.liste_zusatzpfade.clear()
        for pfad in self.fenster.einstellungen.katalog_zusatzpfade:
            eintrag = QListWidgetItem(pfad)
            self.liste_zusatzpfade.addItem(eintrag)

    def _zusatzpfad_hinzufuegen(self):
        ordner = QFileDialog.getExistingDirectory(
            self, "Zusatzpfad für den Katalog wählen", str(Path.home()))
        if not ordner:
            return
        pfad = str(Path(ordner))
        pfade = list(self.fenster.einstellungen.katalog_zusatzpfade)
        if pfad in pfade:
            QMessageBox.information(self, "vstCAT+",
                                   "Dieser Pfad ist bereits eingetragen.")
            return
        # Sicherheits-Prüfung wie bei Quellen (Rekurs-/Home-Schutz):
        # riskante Lagen nur nach ausdrücklicher Bestätigung.
        warnungen = quelle_warnungen(Path(pfad))
        if warnungen:
            text = ("⚠ WARNUNG – dieser Zusatzpfad ist riskant:\n\n"
                    + "\n\n".join("- " + w for w in warnungen)
                    + "\n\nDer Katalog durchsucht ihn nur lesend. "
                    "Trotzdem hinzufügen?")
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
        # Sofortige Wirksamkeit: Katalog gleich neu einlesen
        self.fenster.katalog_reiter.aktualisieren()
