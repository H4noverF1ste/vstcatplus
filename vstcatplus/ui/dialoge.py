# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
"""Central dialogs with translatable button labels.

PyQt6 standard buttons arrive as "Yes/No" without a loaded Qt
translation, so we build our own yes/no and notice dialogs
that hide nothing.
"""
from __future__ import annotations

from ..core.i18n import t


def frage(elter, titel: str, text: str, standard_nein: bool = True) -> bool:
    """Yes/No query with plain buttons. Default: No."""
    from PyQt6.QtWidgets import QMessageBox
    box = QMessageBox(QMessageBox.Icon.Question, titel, text,
                      parent=elter)
    ja = box.addButton(t("Yes"), QMessageBox.ButtonRole.YesRole)
    nein = box.addButton(t("No"), QMessageBox.ButtonRole.NoRole)
    box.setDefaultButton(nein if standard_nein else ja)
    box.exec()
    return box.clickedButton() is ja


def melde_info(elter, titel: str, text: str) -> None:
    from PyQt6.QtWidgets import QMessageBox
    box = QMessageBox(QMessageBox.Icon.Information, titel, text,
                      parent=elter)
    box.addButton(t("OK"), QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def melde_warnung(elter, titel: str, text: str) -> None:
    from PyQt6.QtWidgets import QMessageBox
    box = QMessageBox(QMessageBox.Icon.Warning, titel, text,
                      parent=elter)
    box.addButton(t("OK"), QMessageBox.ButtonRole.AcceptRole)
    box.exec()
