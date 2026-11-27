# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Themes: Hell/Dark wie in den UI-Skizzen, Akzent je Modus.

Farbcodierung (Arbeitsdokument, Entscheidung 5): Modus „Einfach“ =
grüner Akzent, „Fortgeschritten“ = blauer Akzent, in beiden Themes;
Rot bleibt reserviert für Blacklist/Warnungen. Badges: „native“ =
grün-grau, „gebridgt (Wine)“ = bernstein. Nur QSS-Standard (PyQt6 6.2+).
"""
from __future__ import annotations

# Akzente je Modus
AKZENT_EINFACH_HELL = "#4a8c3f"
AKZENT_EINFACH_DUNKEL = "#3f8f46"
AKZENT_FORT_HELL = "#1a4d80"
AKZENT_FORT_DUNKEL = "#2e5a8c"

HELL = {
    "fenster": "#f0f0f0", "flaeche": "#ffffff", "kopf": "#eeeeee",
    "rahmen": "#bbb", "rahmen_dunkel": "#999", "text": "#222",
    "text_grau": "#555", "text_muted": "#888",
    "rot": "#a33", "gruen_text": "#1b5e20", "blau_text": "#12508c",
    "native_bg": "#d8ead8", "native_bd": "#8cb88c",
    "bridged_bg": "#f5e9d0", "bridged_bd": "#c9a35a",
    "bridged_tx": "#7a5a1e",
    "selection_gruen_bg": "#dcedc8", "selection_gruen_bd": "#7cb342",
    "selection_blau_bg": "#e3edfa", "selection_blau_bd": "#6a9ed6",
    "btn_blau_bg": "#e3edfa", "btn_blau_bd": "#6a9ed6",
    "edit_flaeche": "#f9f9f9", "box": "#eeeeee", "box_bd": "#bbb",
}

DUNKEL = {
    "fenster": "#26272b", "flaeche": "#2b2d31", "kopf": "#2f3136",
    "rahmen": "#55585f", "rahmen_dunkel": "#4a4d52", "text": "#e6e6e6",
    "text_grau": "#c9ccd0", "text_muted": "#9aa0a6",
    "rot": "#c98a8a", "gruen_text": "#a8d8a8", "blau_text": "#a9ccea",
    "native_bg": "#2e5d3d", "native_bd": "#57b25c",
    "bridged_bg": "#4d4032", "bridged_bd": "#b08a3a",
    "bridged_tx": "#d6c09a",
    "selection_gruen_bg": "#2e3d2e", "selection_gruen_bd": "#57b25c",
    "selection_blau_bg": "#26344a", "selection_blau_bd": "#6a9ed6",
    "btn_blau_bg": "#26344a", "btn_blau_bd": "#6a9ed6",
    "edit_flaeche": "#26272b", "box": "#33363b", "box_bd": "#6a6d73",
}

VERFUEGBARE_THEMES = {"hell": HELL, "dunkel": DUNKEL}


def akzent(theme: dict, modus: str) -> str:
    """Akzentfarbe für den aktiven Modus (Grün bzw. Blau)."""
    return (AKZENT_EINFACH_HELL if theme is HELL else AKZENT_EINFACH_DUNKEL) \
        if modus == "einfach" else \
        (AKZENT_FORT_HELL if theme is HELL else AKZENT_FORT_DUNKEL)


def akzent_text(theme: dict, modus: str) -> str:
    """Textfarbe, die zum Akzent passt (Auswahl/Markierungen)."""
    return theme["gruen_text"] if modus == "einfach" else theme["blau_text"]


def qss(theme: dict, modus: str) -> str:
    """Zentrales Stylesheet: Flask + Modus-Akzent in einem Durchgang."""
    a = akzent(theme, modus)
    at = akzent_text(theme, modus)
    sel_bg = theme["selection_gruen_bg"] if modus == "einfach" else theme["selection_blau_bg"]
    sel_bd = theme["selection_gruen_bd"] if modus == "einfach" else theme["selection_blau_bd"]
    return f"""
    QMainWindow, QWidget {{ background: {theme['flaeche']}; color: {theme['text']};
        font-family: sans-serif; font-size: 12px; }}
    QWidget#kopfzeile {{ background: {theme['kopf']}; border-bottom: 1px solid {theme['rahmen']}; }}
    QLabel#titel {{ font-size: 14px; font-weight: bold; color: {theme['text']}; background: transparent; }}
    QLabel#statusHeute {{ color: {theme['text_grau']}; font-size: 12px; background: transparent; }}
    QLabel#statuszeile {{ color: {theme['text_grau']}; background: {theme['kopf']}; }}
    QLabel.muted {{ color: {theme['text_muted']}; }}
    QTabWidget::pane {{ border: 1px solid {theme['rahmen']}; top: -1px; }}
    QTabBar::tab {{ background: {theme['box']}; border: 1px solid {theme['rahmen']};
        padding: 5px 14px; margin-right: 2px; color: {theme['text_grau']}; }}
    QTabBar::tab:selected {{ background: {theme['flaeche']}; color: {at};
        font-weight: bold; border: 2px solid {a}; }}
    QPushButton {{ background: {theme['box']}; border: 1px solid {theme['box_bd']};
        padding: 6px 12px; color: {theme['text_grau']}; }}
    QPushButton:hover {{ border-color: {a}; }}
    QPushButton#aktionGross {{ background: {a}; color: #ffffff; font-weight: bold;
        padding: 10px 16px; font-size: 13px; border: none; }}
    QPushButton#aktionGross:hover {{ opacity: 0.9; }}
    QPushButton#modusAktiv {{ background: {a}; color: #ffffff; font-weight: bold;
        padding: 3px 6px; font-size: 12px; border: none; }}
    QPushButton#modusInaktiv {{ background: {theme['box']};
        border: 1px solid {theme['box_bd']}; color: {theme['text_muted']};
        padding: 3px 6px; font-size: 12px; }}
    QLineEdit, QComboBox {{ background: {theme['box']}; border: 1px solid {theme['box_bd']};
        padding: 5px 8px; color: {theme['text_grau']}; }}
    QListWidget, QTableWidget {{ background: {theme['flaeche']};
        border: 1px solid {theme['rahmen']}; color: {theme['text_grau']}; }}
    QListWidget::item:selected, QTableWidget::item:selected {{
        background: {sel_bg}; color: {at}; }}
    QHeaderView::section {{ background: {theme['box']}; color: {theme['text_grau']};
        border: 0; border-bottom: 1px solid {theme['rahmen']}; padding: 5px; }}
    QGroupBox {{ background: {theme['edit_flaeche']}; border: 1px solid {theme['rahmen_dunkel']};
        border-radius: 4px; margin-top: 10px; padding-top: 4px; }}
    QGroupBox::title {{ color: {at}; font-weight: bold; subcontrol-origin: margin;
        left: 10px; top: 0; padding: 0 4px; background: {theme['edit_flaeche']}; }}
    QCheckBox {{ color: {theme['text_grau']}; }}
    QStatusBar {{ background: {theme['kopf']}; color: {theme['text_grau']}; }}
    QTableWidget::item[herkunft="native"] {{ background: {theme['native_bg']};
        color: {theme['gruen_text']}; }}
    QTableWidget::item[herkunft="gebridgt"] {{ background: {theme['bridged_bg']};
        color: {theme['bridged_tx']}; }}
    """


def ist_dunkel_system(app) -> bool:
    """Theme „wie im System“: erkannt über die Farbrolle Window (Text heller als Fläche)."""
    from PyQt6.QtGui import QPalette
    palette = app.palette()
    flaeche = palette.color(QPalette.ColorRole.Window)
    text = palette.color(QPalette.ColorRole.WindowText)
    return text.lightness() > flaeche.lightness()
