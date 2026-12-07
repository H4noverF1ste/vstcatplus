# Version: 0.9.2 (vergeben von Dirk Arnicke, 07.12.2026)
"""Plugin catalog (pillar 2): library of all installed plugins.

Collects native (VST2/VST3/CLAP/LV2) AND bridged plugins with
origin badges, notes and tags. Notes/tags live in a
GUI-owned data file in the user account (section 8, catalog exception);
import/export covers this file as well.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .i18n import t

#: GUI-owned catalog data file (user account only).
STANDARD_DATADATEI = (Path.home() / ".local" / "share" / "vstcatplus"
                      / "katalog.json")

#: GUI-owned subfolder for plugin images (user account only).
BILD_VERZEICHNIS = (Path.home() / ".local" / "share" / "vstcatplus"
                    / "plugin-bilder")

#: Default plugin image folder for the catalog (decision 2026-11-26).
BILD_MASSE = (72, 72)
BILD_FORMATE = (".png", ".jpg", ".jpeg")
#: Formats accepted for IMPORT. The crop & resize dialog can decode
#: all of these; the cropped result is always stored as PNG.
EINGABE_FORMATE = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif",
                   ".tif", ".tiff")
#: Import formats Qt can only read when the image format plugins are
#: installed (Debian/Ubuntu package qt6-image-formats-plugins; PNG, JPG,
#: BMP and GIF are built into Qt).
BILD_PLUGIN_FORMATE = (".webp", ".tif", ".tiff")

#: Native locations the catalog reads (read-only).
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
    schluessel: str          # unique key (name # format # origin)
    name: str
    format: str             # VST2 | VST3 | CLAP | LV2
    herkunft: str            # "native" | "gebridgt (Wine)"
    pfad: str = ""
    bits: str = "?"
    praefix: str = ""        # only meaningful for origin "bridged"
    deaktiviert: bool = False  # on yabridgectl blacklist / not linked
    notiz: str = ""
    tags: list[str] = field(default_factory=list)
    bild: str = ""            # file name in BILD_VERZEICHNIS ("" = none)


# -- Plugin-Bilder (72×72, PNG/JPG) ------------------------------------
def bild_masse(pfad: Path) -> tuple[int, int] | None:
    """Reads the pixel dimensions of a PNG or JPG file (Qt-free).

    Returns (width, height) or None for unknown/broken formats.
    """
    try:
        daten = pfad.read_bytes()[:64 * 1024]
    except OSError:
        return None
    if daten[:8] == b"\x89PNG\r\n\x1a\n":      # PNG: IHDR contains the dimensions
        if len(daten) >= 24 and daten[12:16] == b"IHDR":
            breite = int.from_bytes(daten[16:20], "big")
            hoehe = int.from_bytes(daten[20:24], "big")
            return (breite, hoehe)
        return None
    if daten[:2] == b"\xff\xd8":               # JPG: SOF0/sof2-Marker suchen
        i = 2
        while i + 9 < len(daten):
            if daten[i] != 0xFF:                # bytes up to the next marker
                i += 1
                continue
            marke = daten[i + 1]
            if marke in (0xC0, 0xC2):           # SOF0/SOF2: height, width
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
    """Checks format and size; None = ok, otherwise an error text."""
    pfad = Path(pfad)
    if pfad.suffix.lower() not in BILD_FORMATE:
        return (t("This format is not supported: \"{suffix}\". "
                  "Only PNG and JPG are accepted.")
                .format(suffix=pfad.suffix or t("no extension")))
    if not pfad.is_file():
        return t("The selected file no longer exists.")
    masse = bild_masse(pfad)
    if masse is None:
        return t("The image dimensions could not be read "
                 "(broken or unusual file).")
    if masse != BILD_MASSE:
        return (t("The image has {breite}×{hoehe} pixels - exactly "
                  "{soll_b}×{soll_h} are required.")
                .format(breite=masse[0], hoehe=masse[1],
                        soll_b=BILD_MASSE[0], soll_h=BILD_MASSE[1]))


def bild_entscheidung(pfad: Path) -> str:
    """Decides how a picked image file should be handled (Qt-free).

    Returns one of:
    - "ok":     exact catalog size, can be adopted directly
    - "editor": usable, but needs the crop & resize dialog first
    - error text: unusable (unsupported format or broken file)
    PNG and JPG are measured here (Qt-free); all other import
    formats (WebP, BMP, GIF, TIFF) go straight to the editor,
    where Qt decodes them (a broken file surfaces there as
    "Image could not be loaded."). The editor always stores its
    crop result as PNG.
    """
    pfad = Path(pfad)
    if pfad.suffix.lower() not in EINGABE_FORMATE:
        return (t("This format is not supported: \"{suffix}\". "
                  "Only PNG, JPG, WebP, BMP, GIF and TIFF are "
                  "accepted.")
                .format(suffix=pfad.suffix or t("no extension")))
    if not pfad.is_file():
        return t("The selected file no longer exists.")
    if pfad.suffix.lower() in BILD_FORMATE:
        masse = bild_masse(pfad)
        if masse is None:
            return t("The image dimensions could not be read "
                      "(broken or unusual file).")
        return "ok" if masse == BILD_MASSE else "editor"
    return "editor"


def bild_lade_hinweis(suffix: str) -> str | None:
    """Hint text for formats Qt can only read with the image format
    plugins (Debian/Ubuntu package qt6-image-formats-plugins).

    Returns the hint for .webp/.tif/.tiff (case-insensitive),
    otherwise None. The UI appends it when the editor could not
    decode a file, so the user gets a remedy instead of a bare
    "Image could not be loaded.".
    """
    if suffix.lower() in BILD_PLUGIN_FORMATE:
        return t("Qt on this system could not read this format. "
                 "The Qt image format plugins provide WebP and TIFF "
                 "support (Debian/Ubuntu: sudo apt install "
                 "qt6-image-formats-plugins).")
    return None


#: Minimum side length of a crop selection, in ORIGINAL pixels.
#: Prevents the 72x72 target from blowing up a degenerate sliver.
BILD_CROP_MIN = 8


def bild_crop_rechteck(auswahl: tuple[int, int, int, int],
                       ansicht: tuple[int, int],
                       original: tuple[int, int]) -> tuple[int, int, int, int]:
    """Converts a selection made on the scaled preview back to
    original pixel coordinates (pure, Qt-free - therefore testable).

    auswahl:  (x, y, width, height) in preview pixels (square)
    ansicht:  (width, height) of the scaled preview
    original: (width, height) of the original image
    The result is clamped to the image, kept square and at least
    BILD_CROP_MIN px wide (or as small as the image allows).
    Degenerate inputs (zero dimensions) yield (0, 0, 0, 0).
    """
    ax, ay, ab, ah = (int(wert) for wert in auswahl)
    vw, vh = (int(wert) for wert in ansicht)
    obw, obh = (int(wert) for wert in original)
    if vw <= 0 or vh <= 0 or obw <= 0 or obh <= 0:
        return (0, 0, 0, 0)
    faktor_x = obw / vw
    faktor_y = obh / vh
    x = int(ax * faktor_x)
    y = int(ay * faktor_y)
    kante = min(int(ab * faktor_x), int(ah * faktor_y))
    kante = min(kante, obw, obh)
    kante = max(kante, min(BILD_CROP_MIN, obw, obh))
    x = max(0, min(x, obw - kante))
    y = max(0, min(y, obh - kante))
    return (x, y, kante, kante)


def _ist_unter(pfad: Path, basis: Path) -> bool:
    try:
        pfad.relative_to(basis)
        return True
    except ValueError:
        return False


def _eintrag_schluessel(name: str, fmt: str, herkunft: str) -> str:
    return f"{name}#{fmt}#{herkunft}"


def _zusatzpfad_format(kind: Path) -> Optional[str]:
    """Detects the plugin format of a find in an extra path."""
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
    """Lists natively installed plugins (LV2 folders, VST3 bundles, .so).

    Extra paths (settings → catalog data) are searched with their own
    format detection per find: .lv2 folder → LV2, .vst3 bundle → VST3,
    .so → VST2, .clap → CLAP. Missing paths are silently skipped;
    the yabridge locations stay excluded (here too: never collect
    anything from them as "native").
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
                # Recursion guard: never collect anything from the
                # yabridge locations as "native" (incl. nested chains)
                _aufnehmen(kind, fmt)

    for basis in (zusatzpfade or []):
        basis = Path(basis)
        if not basis.is_dir():
            continue                      # missing path: skip silently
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
    """Lists plugins linked via yabridge (from the yabridge locations)."""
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
    """Full library + notes/tags with data-file persistence."""

    def __init__(self, datadatei: Optional[Path] = None):
        self.datadatei = Path(datadatei or STANDARD_DATADATEI)
        self.eintraege: dict[str, KatalogEintrag] = {}
        self.laden()

    # -- Aufbau ----------------------------------------------------------
    def aktualisieren(self, zusatzpfade: Optional[list[Path]] = None) -> None:
        """Merges system state (native + bridged) with our own notes."""
        frisch = {e.schluessel: e for e in
                  native_scannen(zusatzpfade) + gebridgt_scannen()}
        for schluessel, alt in self.eintraege.items():
            if schluessel in frisch:
                neu = frisch[schluessel]
                neu.notiz = alt.notiz
                neu.tags = alt.tags
                neu.bild = alt.bild
        # Notes about plugin files that are not (yet) on the system
        # are kept as "disabled/remembered" entries.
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

    # -- Search/filter (fixed columns, as in the UI concept) ---------
    def suchen(self, text: str = "", format_: str = "all",
               herkunft: str = "all", tag: str = "all") -> list[KatalogEintrag]:
        text = text.lower().strip()
        treffer = []
        for e in self.eintraege.values():
            if format_ != "all" and e.format != format_:
                continue
            if herkunft != "all" and e.herkunft != herkunft:
                continue
            if tag != "all" and tag not in e.tags:
                continue
            heuhaufen = " ".join([e.name, e.pfad, " ".join(e.tags), e.notiz]).lower()
            if text and text not in heuhaufen:
                continue
            treffer.append(e)
        return sorted(treffer, key=lambda e: e.name.lower())

    # -- plugin images (72×72, own subfolder) ---------------------------
    def bild_setzen(self, schluessel: str, quelldatei: Path,
                    pruefen: bool = True) -> str | None:
        """Checks the image and copies it into our own subfolder.

        Returns None = ok; otherwise an error text (the UI shows it).
        The image is NEVER modified at the pick location, but copied
        to BILD_VERZEICHNIS (GUI-owned area in the user account).
        pruefen=False skips the format/size check and is reserved for
        images the UI has just processed itself (crop & resize dialog
        output): the dialog produces the exact catalog format.
        """
        if schluessel not in self.eintraege:
            return t("Internal error: plugin not in the catalog.")
        quelldatei = Path(quelldatei)
        fehler = bild_pruefen(quelldatei) if pruefen else None
        if fehler:
            return fehler
        try:
            BILD_VERZEICHNIS.mkdir(parents=True, exist_ok=True)
            # file name from key (safe: no /, # or spaces)
            sicher = (schluessel.replace("/", "_").replace("#", "-")
                      .replace(" ", "_"))
            ziel = (BILD_VERZEICHNIS
                    / (sicher + quelldatei.suffix.lower()))
            daten = quelldatei.read_bytes()
            ziel.write_bytes(daten)          # copy, original stays untouched
        except OSError as ausnahme:
            return t("Image could not be copied: {ausnahme}")\
                .format(ausnahme=ausnahme)
        eintrag = self.eintraege[schluessel]
        eintrag.bild = ziel.name              # suffix = real format
        self.speichern()
        return None

    def bild_pfad(self, schluessel: str) -> Optional[Path]:
        """Full path to the image (or None), for display only."""
        e = self.eintraege.get(schluessel)
        if not e or not e.bild:
            return None
        pfad = BILD_VERZEICHNIS / e.bild
        return pfad if pfad.is_file() else None

    # -- Import/export (data file, user account) ----------------------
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
                continue          # only adopt notes for known plugins
            self.eintraege[schluessel].notiz = meta.get("notiz", "")
            self.eintraege[schluessel].tags = list(meta.get("tags", []))
            self.eintraege[schluessel].bild = meta.get("bild", "")
        self.speichern()
        return len(daten)
