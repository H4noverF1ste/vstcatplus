# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Zentrale Dialoge mit deutschen Beschriftungen.

PyQt6-Standardbuttons kommen ohne geladene Qt-Übersetzung daher als
„Yes/No“ – die Arbeitsversion des GUI ist aber komplett deutsch.
Darum: eigene Ja/Nein- und Hinweis-Dialoge, die nichts verstecken.
"""
from __future__ import annotations


def frage(elter, titel: str, text: str, standard_nein: bool = True) -> bool:
    """Ja/Nein-Abfrage mit deutschen Buttons. Voreinstellung: Nein."""
    from PyQt6.QtWidgets import QMessageBox
    box = QMessageBox(QMessageBox.Icon.Question, titel, text,
                      parent=elter)
    ja = box.addButton("Ja", QMessageBox.ButtonRole.YesRole)
    nein = box.addButton("Nein", QMessageBox.ButtonRole.NoRole)
    box.setDefaultButton(nein if standard_nein else ja)
    box.exec()
    return box.clickedButton() is ja


def melde_info(elter, titel: str, text: str) -> None:
    from PyQt6.QtWidgets import QMessageBox
    box = QMessageBox(QMessageBox.Icon.Information, titel, text,
                      parent=elter)
    box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def melde_warnung(elter, titel: str, text: str) -> None:
    from PyQt6.QtWidgets import QMessageBox
    box = QMessageBox(QMessageBox.Icon.Warning, titel, text,
                      parent=elter)
    box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
    box.exec()
