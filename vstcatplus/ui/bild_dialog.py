# Version: 0.9.2 (vergeben von Dirk Arnicke, 07.12.2026)
"""Crop & resize dialog for plugin images.

Opens when a picked image does not have the catalog format (72x72).
The user drags a square selection across a scaled preview; "Apply"
crops that selection, scales it to exactly 72x72 and saves it as a
temporary PNG, which the caller hands to the catalog via
bild_setzen(..., pruefen=False). Qt lives here; the pure coordinate
math (bild_crop_rechteck) lives in core and is unit-tested.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton,
                             QRubberBand, QVBoxLayout)

from ..core.catalog import BILD_MASSE, bild_crop_rechteck
from ..core.i18n import t

#: Preview area: the image is scaled to fit inside (aspect preserved).
VORSCHAU_MAX = QSize(480, 360)
#: Minimum drag size of the selection, in preview pixels.
MIN_AUSWAHL_PX = 8


class _VorschauLabel(QLabel):
    """Preview that reports mouse drags to the dialog (square selects)."""

    def __init__(self, dialog: "BildDialog"):
        super().__init__()
        self._dialog = dialog
        self._start = None

    def mousePressEvent(self, ereignis):
        if ereignis.button() == Qt.MouseButton.LeftButton:
            self._start = ereignis.position().toPoint()
            self._dialog.auswahl_beginnen(self._start)

    def mouseMoveEvent(self, ereignis):
        if self._start is not None:
            self._dialog.auswahl_aktualisieren(self._start,
                                               ereignis.position().toPoint())

    def mouseReleaseEvent(self, ereignis):
        if self._start is not None:
            self._dialog.auswahl_beenden(self._start,
                                        ereignis.position().toPoint())
            self._start = None


class BildDialog(QDialog):
    """Asks the user for a square crop; result lands in self.ergebnis."""

    def __init__(self, quelldatei: Path, eltern=None):
        super().__init__(eltern)
        self.setWindowTitle(t("Crop plugin image"))
        self.original = QImage(str(quelldatei))
        self.ergebnis: Path | None = None
        self.auswahl: QRect | None = None
        if self.original.isNull():
            # The header was readable (core decided "editor"), but Qt
            # cannot decode the pixels after all.
            raise ValueError(t("Image could not be loaded."))

        skaliert = self.original.scaled(
            VORSCHAU_MAX, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation)
        self.ansicht_masse = (skaliert.width(), skaliert.height())

        layout = QVBoxLayout(self)
        hinweis = QLabel(t("Drag a square selection onto the image. "
                           "It will be scaled to 72×72."))
        hinweis.setWordWrap(True)
        layout.addWidget(hinweis)

        self.vorschau = _VorschauLabel(self)
        self.vorschau.setPixmap(QPixmap.fromImage(skaliert))
        self.vorschau.setFixedSize(skaliert.size())
        layout.addWidget(self.vorschau)
        self.gummiband = QRubberBand(QRubberBand.Shape.Rectangle, self.vorschau)

        self.status = QLabel(t("Selection: none"))
        layout.addWidget(self.status)

        knopf_zeile = QHBoxLayout()
        uebernehmen = QPushButton(t("Apply"))
        uebernehmen.setDefault(True)
        uebernehmen.clicked.connect(self._uebernehmen)
        zuruecksetzen = QPushButton(t("Reset selection"))
        zuruecksetzen.clicked.connect(self._zuruecksetzen)
        abbrechen = QPushButton(t("Cancel"))
        abbrechen.clicked.connect(self.reject)
        knopf_zeile.addStretch(1)
        knopf_zeile.addWidget(uebernehmen)
        knopf_zeile.addWidget(zuruecksetzen)
        knopf_zeile.addWidget(abbrechen)
        layout.addLayout(knopf_zeile)

    # -- selection handling ------------------------------------------------
    def _quadrat(self, start, ende) -> QRect | None:
        """Square inside the preview, following the drag direction."""
        b, h = self.ansicht_masse
        sx = max(0, min(int(start.x()), b - 1))
        sy = max(0, min(int(start.y()), h - 1))
        seite = min(abs(int(ende.x()) - sx), abs(int(ende.y()) - sy))
        raum_x = (b - sx) if ende.x() >= sx else (sx + 1)
        raum_y = (h - sy) if ende.y() >= sy else (sy + 1)
        seite = min(seite, raum_x, raum_y)
        if seite < MIN_AUSWAHL_PX:
            return None
        x2 = sx + (seite if ende.x() >= sx else -seite)
        y2 = sy + (seite if ende.y() >= sy else -seite)
        return QRect(min(sx, x2), min(sy, y2), seite, seite)

    def auswahl_beginnen(self, punkt) -> None:
        self.auswahl = None
        self.gummiband.hide()
        self._status_aktualisieren()

    def auswahl_aktualisieren(self, start, ende) -> None:
        rechteck = self._quadrat(start, ende)
        if rechteck is None:
            return
        self.auswahl = rechteck
        self.gummiband.setGeometry(rechteck)
        self.gummiband.show()
        self._status_aktualisieren()

    def auswahl_beenden(self, start, ende) -> None:
        self.auswahl_aktualisieren(start, ende)

    def _status_aktualisieren(self) -> None:
        if self.auswahl is None:
            self.status.setText(t("Selection: none"))
            return
        x, y, b, h = bild_crop_rechteck(
            (self.auswahl.x(), self.auswahl.y(),
             self.auswahl.width(), self.auswahl.height()),
            self.ansicht_masse, (self.original.width(), self.original.height()))
        self.status.setText(
            t("Selection: {b}×{h} px (scaled to {soll_b}×{soll_h})")
            .format(b=b, h=h, soll_b=BILD_MASSE[0], soll_h=BILD_MASSE[1]))

    # -- actions ------------------------------------------------------------
    def _uebernehmen(self) -> None:
        if self.auswahl is None:
            return
        x, y, b, h = bild_crop_rechteck(
            (self.auswahl.x(), self.auswahl.y(),
             self.auswahl.width(), self.auswahl.height()),
            self.ansicht_masse, (self.original.width(), self.original.height()))
        ausschnitt = self.original.copy(x, y, b, h)
        ziel = ausschnitt.scaled(
            BILD_MASSE[0], BILD_MASSE[1],
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation)
        datei = tempfile.NamedTemporaryFile(
            suffix=".png", prefix="vstcatplus_", delete=False)
        try:
            datei.close()
            if not ziel.save(datei.name, "PNG"):
                raise OSError("save failed")
        except OSError:
            Path(datei.name).unlink(missing_ok=True)
            raise
        self.ergebnis = Path(datei.name)
        self.accept()

    def _zuruecksetzen(self) -> None:
        self.auswahl = None
        self.gummiband.hide()
        self._status_aktualisieren()
