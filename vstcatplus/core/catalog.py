# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
"""Plugin-Katalog (Säule 2): Bibliothek aller installierten Plugins.

Erfasst native (VST2/VST3/CLAP/LV2) UND gebridgte Plugins mit
Herkunfts-Kennzeichnung, Notizen und Tags. Notizen/Tags liegen in einer
GUI-eigenen Datendatei im Benutzerkonto (Abschnitt 8, Ausnahme Katalog);
Import/Export deckt diese Datei mit ab.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

#: GUI-eigene Katalog-Datendatei (nur im Benutzerkonto).
STANDARD_DATADATEI = (Path.home() / ".local" / "share" / "vstcatplus"
                      / "katalog.json")

#: GUI-eigener Unterordner für Plugin-Bilder (nur im Benutzerkonto).
BILD_VERZEICHNIS = (Path.home() / ".local" / "share" / "vstcatplus"
                    / "plugin-bilder")

#: Vorgabe für Plugin-Bilder im Katalog (Festlegung 26.11.2026).
BILD_MASSE = (72, 72)
BILD_FORMATE = (".png", ".jpg", ".jpeg")

#: Native Ablagen, die der Katalog einliest (Nur-Lese).
NATIVE_SUCHPFADE = {
    "LV2": [
        Path.home() / ".lv2",
        Path("/usr/lib/lv2"),
        Path("/usr/local/lib/lv2"),
    ],
    "VST3": [
        Path.home() / ".vst3",
        Path("/usr/lib/vst3"),
        Path("/usr/local/lib/vst3"),
    ],
    "VST2": [
        Path.home() / ".vst",
        Path("/usr/lib/vst"),
        Path("/usr/local/lib/vst"),
    ],
    "CLAP": [
        Path.home() / ".clap",
        Path("/usr/lib/clap"),
    ],
}

@dataclass
class KatalogEintrag:
    schluessel: str          # eindeutiger Schlüssel (Name # Format # Herkunft)
    name: str
    format: str             # VST2 | VST3 | CLAP | LV2
    herkunft: str            # "native" | "gebridgt (Wine)"
    pfad: str = ""
    bits: str = "?"
    praefix: str = ""        # nur sinnvoll bei Herkunft "gebridgt"
    deaktiviert: bool = False  # auf yabridgectl-Blacklist / nicht verlinkt
    notiz: str = ""
    tags: list[str] = field(default_factory=list)
    bild: str = ""            # Dateiname in BILD_VERZEICHNIS ("" = keins)


# -- Plugin-Bilder (72×72, PNG/JPG) ------------------------------------
def bild_masse(pfad: Path) -> tuple[int, int] | None:
    """Liest die Pixelmaße einer PNG- oder JPG-Datei (Qt-frei).

    Rückgabe (breite, hoehe) oder None bei unbekanntem/defektem Format.
    """
    try:
        daten = pfad.read_bytes()[:64 * 1024]
    except OSError:
        return None
    if daten[:8] == b"\x89PNG\r\n\x1a\n":      # PNG: IHDR enthält die Maße
        if len(daten) >= 24 and daten[12:16] == b"IHDR":
            breite = int.from_bytes(daten[16:20], "big")
            hoehe = int.from_bytes(daten[20:24], "big")
            return (breite, hoehe)
        return None
    if daten[:2] == b"\xff\xd8":               # JPG: SOF0/sof2-Marker suchen
        i = 2
        while i + 9 < len(daten):
            if daten[i] != 0xFF:                # Bytes bis zum nächsten Marker
                i += 1
                continue
            marke = daten[i + 1]
            if marke in (0xC0, 0xC2):           # SOF0/SOF2: Hoehe, Breite
                hoehe = int.from_bytes(daten[i + 5:i + 7], "big")
                breite = int.from_bytes(daten[i + 7:i + 9], "big")
                return (breite, hoehe)
            if marke in (0xD8, 0x01) or 0xD0 <= marke <= 0xD7:
                i += 2
                continue
            laenge = int.from_bytes(daten[i + 2:i + 4], "big")
            if laenge < 2:
                return None
            i += 2 + laenge
        return None
    return None


def bild_pruefen(pfad: Path) -> str | None:
    """Prüft Format und Größe; None = okay, sonst Fehlermeldungstext."""
    pfad = Path(pfad)
    if pfad.suffix.lower() not in BILD_FORMATE:
        return (f"Dieses Format wird nicht unterstützt: "
                f"„{pfad.suffix or 'ohne Endung'}“. "
                "Akzeptiert werden nur PNG und JPG.")
    if not pfad.is_file():
        return "Die ausgewählte Datei existiert nicht (mehr)."
    masse = bild_masse(pfad)
    if masse is None:
        return ("Die Bildmaße konnten nicht gelesen werden "
                "(defekte oder ungewöhnliche Datei).")
    if masse != BILD_MASSE:
        return (f"Das Bild hat {masse[0]}×{masse[1]} Pixel – "
                f"erforderlich sind genau {BILD_MASSE[0]}×{BILD_MASSE[1]} "
                "Pixel.")


def _ist_unter(pfad: Path, basis: Path) -> bool:
    try:
        pfad.relative_to(basis)
        return True
    except ValueError:
        return False


def _eintrag_schluessel(name: str, fmt: str, herkunft: str) -> str:
    return f"{name}#{fmt}#{herkunft}"


def _zusatzpfad_format(kind: Path) -> Optional[str]:
    """Erkennt das Plugin-Format eines Fundes in einem Zusatzpfad."""
    if kind.is_dir():
        if kind.name.endswith(".lv2"):
            return "LV2"
        if kind.name.endswith(".vst3"):
            return "VST3"
        return None
    if kind.suffix == ".so":
        return "VST2"
    if kind.suffix == ".clap":
        return "CLAP"
    return None


def native_scannen(zusatzpfade: Optional[list[Path]] = None
                   ) -> list[KatalogEintrag]:
    """Listet nativ installierte Plugins (LV2-Ordner, VST3-Bundles, .so).

    Zusatzpfade (Einstellungen → Katalogdaten) werden mit eigener
    Format-Erkennung je Fund durchsucht: .lv2-Ordner → LV2,
    .vst3-Bundle → VST3, .so → VST2, .clap → CLAP. Fehlende Pfade
    werden still übergangen; die yabridge-Ablagen bleiben ausgespart
    (auch hier: nichts aus ihnen als „native“ einsammeln).
    """
    eintraege: list[KatalogEintrag] = []
    from .yabridge import ZIEL_VERZEICHNISSE
    ablagen = [z.resolve() for z in ZIEL_VERZEICHNISSE.values()]
    vorhandene = set()

    def _aufnehmen(kind: Path, fmt: str):
        try:
            pfad_abs = kind.resolve()
        except OSError:
            return
        if any(_ist_unter(pfad_abs, a) or pfad_abs.name == "yabridge"
               for a in ablagen):
            return
        schluessel = _eintrag_schluessel(kind.name, fmt, "native")
        if schluessel in vorhandene:
            return
        vorhandene.add(schluessel)
        eintraege.append(KatalogEintrag(
            schluessel=schluessel,
            name=kind.name, format=fmt, herkunft="native",
            pfad=str(kind), bits="64-Bit"))

    for fmt, pfaden in NATIVE_SUCHPFADE.items():
        for basis in pfaden:
            if not basis.is_dir():
                continue
            try:
                kinder = list(basis.iterdir())
            except OSError:
                continue
            for kind in kinder:
                geeignet = (
                    kind.is_dir() and
                    (fmt == "LV2" and kind.name.endswith(".lv2") or
                     fmt == "VST3" and kind.name.endswith(".vst3"))
                ) or (kind.is_file() and kind.suffix in (".so", ".clap"))
                if not geeignet:
                    continue
                # Rekurs-Schutz: nichts aus den yabridge-Ablagen als
                # "native" einsammeln (auch keine yabridge/yabridge-Ketten)
                _aufnehmen(kind, fmt)

    for basis in (zusatzpfade or []):
        basis = Path(basis)
        if not basis.is_dir():
            continue                      # fehlender Pfad: still
        try:
            kinder = list(basis.iterdir())
        except OSError:
            continue
        for kind in kinder:
            fmt = _zusatzpfad_format(kind)
            if fmt:
                _aufnehmen(kind, fmt)
    return eintraege


def gebridgt_scannen() -> list[KatalogEintrag]:
    """Listet über yabridge verlinkte Plugins (aus den yabridge-Ablagen)."""
    from .yabridge import ZIEL_VERZEICHNISSE
    eintraege: list[KatalogEintrag] = []
    for fmt, verzeichnis in ZIEL_VERZEICHNISSE.items():
        if not verzeichnis.is_dir():
            continue
        for kind in verzeichnis.iterdir():
            eintraege.append(KatalogEintrag(
                schluessel=_eintrag_schluessel(kind.name, fmt, "gebridgt (Wine)"),
                name=kind.name, format=fmt, herkunft="gebridgt (Wine)",
                pfad=str(kind), praefix=""))
    return eintraege


class Katalog:
    """Vollständige Bibliothek + Notizen/Tags mit Datendatei-Persistenz."""

    def __init__(self, datadatei: Optional[Path] = None):
        self.datadatei = Path(datadatei or STANDARD_DATADATEI)
        self.eintraege: dict[str, KatalogEintrag] = {}
        self.laden()

    # -- Aufbau ----------------------------------------------------------
    def aktualisieren(self, zusatzpfade: Optional[list[Path]] = None) -> None:
        """Merged Systemzustand (native + gebridgt) mit den eigenen Notizen."""
        frisch = {e.schluessel: e for e in
                  native_scannen(zusatzpfade) + gebridgt_scannen()}
        for schluessel, alt in self.eintraege.items():
            if schluessel in frisch:
                neu = frisch[schluessel]
                neu.notiz = alt.notiz
                neu.tags = alt.tags
                neu.bild = alt.bild
        # Notizen zu Plugin-Dateien, die (noch) nicht im System liegen,
        # bleiben als "deaktiviert/erinnerter" Eintrag erhalten.
        for schluessel, alt in self.eintraege.items():
            if schluessel not in frisch:
                alt.deaktiviert = True
                frisch[schluessel] = alt
        self.eintraege = frisch
        self.speichern()

    # -- Notizen/Tags ----------------------------------------------------
    def notiz_setzen(self, schluessel: str, notiz: str) -> None:
        self.eintraege[schluessel].notiz = notiz
        self.speichern()

    def tag_hinzufuegen(self, schluessel: str, tag: str) -> None:
        tag = tag.strip().lstrip("#")
        if tag and tag not in self.eintraege[schluessel].tags:
            self.eintraege[schluessel].tags.append(tag)
            self.speichern()

    def tag_entfernen(self, schluessel: str, tag: str) -> None:
        if tag in self.eintraege[schluessel].tags:
            self.eintraege[schluessel].tags.remove(tag)
            self.speichern()

    def alle_tags(self) -> list[str]:
        menge: set[str] = set()
        for e in self.eintraege.values():
            menge.update(e.tags)
        return sorted(menge)

    # -- Suche/Filter (fest verdrahtete Spalten, wie im UI-Konzept) -------
    def suchen(self, text: str = "", format_: str = "alle",
               herkunft: str = "alle", tag: str = "alle") -> list[KatalogEintrag]:
        text = text.lower().strip()
        treffer = []
        for e in self.eintraege.values():
            if format_ != "alle" and e.format != format_:
                continue
            if herkunft != "alle" and e.herkunft != herkunft:
                continue
            if tag != "alle" and tag not in e.tags:
                continue
            heuhaufen = " ".join([e.name, e.pfad, " ".join(e.tags), e.notiz]).lower()
            if text and text not in heuhaufen:
                continue
            treffer.append(e)
        return sorted(treffer, key=lambda e: e.name.lower())

    # -- Plugin-Bilder (72×72, eigener Unterordner) ----------------------
    def bild_setzen(self, schluessel: str, quelldatei: Path) -> str | None:
        """Prüft das Bild und kopiert es in den eigenen Unterordner.

        Rückgabe None = okay; sonst Fehlermeldungstext (UI zeigt ihn).
        Das Bild wird NIE am Ort der Auswahl verändert, sondern nach
        BILD_VERZEICHNIS kopiert (GUI-eigener Bereich im Benutzerkonto).
        """
        if schluessel not in self.eintraege:
            return "Interner Fehler: Plugin nicht im Katalog."
        quelldatei = Path(quelldatei)
        fehler = bild_pruefen(quelldatei)
        if fehler:
            return fehler
        try:
            BILD_VERZEICHNIS.mkdir(parents=True, exist_ok=True)
            # Dateiname aus Schlüssel (sicher: ohne /, #, Leerzeichen)
            sicher = (schluessel.replace("/", "_").replace("#", "-")
                      .replace(" ", "_"))
            ziel = (BILD_VERZEICHNIS
                    / (sicher + quelldatei.suffix.lower()))
            daten = quelldatei.read_bytes()
            ziel.write_bytes(daten)          # Kopie, Original bleibt unangetastet
        except OSError as ausnahme:
            return f"Bild konnte nicht kopiert werden: {ausnahme}"
        eintrag = self.eintraege[schluessel]
        eintrag.bild = ziel.name              # Endung = echtes Format
        self.speichern()
        return None

    def bild_pfad(self, schluessel: str) -> Optional[Path]:
        """Voller Pfad zum Bild (oder None), nur für die Anzeige."""
        e = self.eintraege.get(schluessel)
        if not e or not e.bild:
            return None
        pfad = BILD_VERZEICHNIS / e.bild
        return pfad if pfad.is_file() else None

    # -- Import/Export (Datendatei, im Benutzerkonto) --------------------
    def speichern(self) -> None:
        self.datadatei.parent.mkdir(parents=True, exist_ok=True)
        daten = {s: {"notiz": e.notiz, "tags": e.tags,
                     **({"bild": e.bild} if e.bild else {})}
                 for s, e in self.eintraege.items()
                 if e.notiz or e.tags or e.bild}
        self.datadatei.write_text(
            json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")

    def laden(self) -> None:
        self.eintraege = {}
        if not self.datadatei.is_file():
            return
        try:
            daten = json.loads(self.datadatei.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        for schluessel, meta in daten.items():
            try:
                name, fmt, herkunft = schluessel.split("#", 2)
            except ValueError:
                continue
            e = KatalogEintrag(schluessel=schluessel, name=name,
                               format=fmt, herkunft=herkunft,
                               notiz=meta.get("notiz", ""),
                               tags=list(meta.get("tags", [])),
                               bild=meta.get("bild", ""))
            self.eintraege[schluessel] = e

    def exportieren(self, zieldatei: Path) -> None:
        zieldatei.write_text(
            json.dumps({s: {"notiz": e.notiz, "tags": e.tags,
                            **({"bild": e.bild} if e.bild else {})}
                        for s, e in self.eintraege.items()
                        if e.notiz or e.tags or e.bild},
                       ensure_ascii=False, indent=2),
            encoding="utf-8")

    def importieren(self, quelldatei: Path) -> int:
        daten = json.loads(quelldatei.read_text(encoding="utf-8"))
        for schluessel, meta in daten.items():
            if schluessel not in self.eintraege:
                continue          # nur Notizen zu bekannten Plugins übernehmen
            self.eintraege[schluessel].notiz = meta.get("notiz", "")
            self.eintraege[schluessel].tags = list(meta.get("tags", []))
            self.eintraege[schluessel].bild = meta.get("bild", "")
        self.speichern()
        return len(daten)
