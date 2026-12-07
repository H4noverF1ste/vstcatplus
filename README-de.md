<p align="center">
  <img src="vstcatplus/assets/logo.png" alt="vstCAT+" width="256">
</p>

# vstCAT+ – Plugin-Katalog für Linux mit integriertem yabridge-GUI

Grafisches Frontend für [yabridge](https://github.com/robbert-vdh/yabridge)
/ `yabridgectl` unter Linux, plus ein vollständiger Katalog deiner
installierten Plugins.

[Englische Version: README.md](README.md)

Wer unter Linux musiziert und dabei Plugins benutzt, kennt es
vielleicht: Die Zahl der Plugins wächst beständig, und irgendwann
verliert man den Überblick. Vielleicht möchte man doch das ein
oder andere Windows-VST-Plugin benutzen, aber yabridge als
CLI-Tool ist halt umständlich, dank der teils langen Pfade der
Wine-Installationen mit verschiedenen Präfixen und so weiter.
Hier kommt vstCAT+ ins Spiel.

<p align="center">
  <img src="vstcatplus/assets/screenshot.png" alt="vstCAT+ Katalogansicht (dunkles Theme)" width="720">
</p>

## Was vstCAT+ tut

1. **Yabridge-Verwaltung:** ein Zwei-Fenster-Commander (links Quelle,
   rechts Ziel, Mitte Aktionen) als Wrapper um `yabridgectl`. Ein
   reiner Wrapper – keine eigene Audio-Logik, keine Wine-Konfiguration.
2. **Plugin-Katalog:** eine Bibliothek über **alle** installierten
   Plugins (native VST2/VST3/CLAP/LV2 plus gebridgte Windows-Plugins),
   jeweils mit Herkunfts-Kennzeichnung, Notizen, Tags und Bild –
   gespeichert in einer GUI-eigenen Datendatei.

Zwei Modi, jederzeit umschaltbar: **Einfach** (grüner Akzent) mit dem
Alltags-Workflow und **Fortgeschritten** (blauer Akzent) mit
Einzelschritten, Optionen und Filtern. Themes: **Hell**, **Dunkel**
und **Wie im System**.

## Voraussetzungen

| Komponente | Minimum | Hinweis |
|---|---|---|
| Python | 3.10 | |
| PyQt6 | 6.2 | Distro-Paket empfohlen (`python3-pyqt6`) |
| yabridge | 5.0 | Update-Prüfung gegen die GitHub-Releases |
| Wine | – | bewusst NICHT Teil von GUI/Startprüfung (Usersache) |

## Start

```bash
./preflight.sh        # prüft Python/PyQt6 (mit Distro-Kurzanleitung) und startet
```

oder direkt: `python3 -m vstcatplus.main`

**Start-Ablauf:** Für frühestens drei Sekunden erscheint das
vstCAT+-Logo als transparenter Splash, zentriert auf dem
**Primärmonitor** (auch bei Mehrmonitor-Setups). Danach öffnet sich
das Anwendungsfenster **maximiert** (mit Titelleiste, keine
Vollbildmaske).

**Ohne installiertes yabridge** erscheint beim Start eine geführte
Abfrage: Ist es installiert? → Binary/Ordner wählen (inkl. Hinweis
auf Systemverzeichnisse) → sonst Installationsangebot (Arch:
AUR-Hinweis; sonst: GitHub-Release nach `~/.local/share/yabridge`,
nur nach ausdrücklicher Bestätigung). Downloads kommen ausschließlich
aus den offiziellen GitHub-Releases – niemals von yabridge.org
(Fake-Seite).

### Desktop-Integration (optional)

Um vstCAT+ aus dem Anwendungsmenü zu starten, kopiere die Vorlage
`vstcatplus.desktop` nach `~/.local/share/applications/` und passe
die drei mit `# ADJUST` markierten Zeilen an den Ort deines
Checkouts an (`Exec`, `Path`, `Icon`). Wirksam beim nächsten Login.

### Installation als Debian-Paket (optional)

Unter Debian, Ubuntu, Mint und Derivaten lässt sich vstCAT+ als
Systempaket installieren. Die Paketierung liegt in `packaging/deb/`;
ein Befehl aus der Projektwurzel baut sie:

```bash
./packaging/deb/build_deb.sh      # erzeugt build/vstcatplus_<version>-1_all.deb
sudo apt install ./build/vstcatplus_<version>-1_all.deb
```

`apt` zieht die Abhängigkeiten (Python, PyQt6) aus den Repositories
deiner Distribution; yabridge wird als Empfehlung installiert. Der
Anwendungsmenü-Eintrag wird automatisch registriert.

## Bedienung

### Yabridge-Reiter

- **Quelle (links, Windows-Seite):** Wähle den Ordner, der die
  `.dll`/`.vst3`/`.clap`-Dateien eines installierten Plugins enthält.
  Doppelklick auf einen gefundenen Eintrag wählt dessen
  übergeordneten Ordner. Die Info-Zeile zeigt, wie viele Plugins
  gefunden wurden; riskante Orte (Home-Verzeichnis,
  yabridge-Ablagen) lösen eine Warnung aus, bevor etwas eingebunden
  wird.
- **Ziel (rechts, yabridge-Ablagen):** zeigt die verlinkten Plugins
  und ihren Status. Ein ausgewähltes Plugin lässt sich deaktivieren
  (Blacklist + Sync) – es wird nur der Link DIESES Plugins entfernt,
  nichts anderes.
- **Einbinden & synchronisieren (Mitte):** der Alltags-Knopf –
  registriert die Quelle und führt den Sync in einem Rutsch aus.
- **Nur im Modus Fortgeschritten:** Einzelschritte (Quelle registrieren
  via `add`, erster `sync` zum Verlinken), die Sync-Optionen
  `--prune`, `--verbose`, `--force`, `--no-verify` sowie das
  Abmelden eines Quellverzeichnisses (`rm`).

### Katalog-Reiter

Alle installierten Plugins in einer Tabelle: Name, Format, Herkunft
(nativ vs. gebridgt via Wine), Bits, Notizen, Tags, Bild. Durchsuchbar
nach Name, Hersteller und Tag; filterbar nach Format, Herkunft und
Tag. Notizen und Tags liegen in der GUI-eigenen Datendatei und
überstehen Neu-Scans. Jeder Eintrag kann ein 72×72-Bild tragen:
Wählst du ein Foto (PNG, JPG, WebP, BMP, GIF oder TIFF), öffnet
sich der integrierte Zuschneide-Editor (Crop & Resize), externe
Bildbearbeitung ist nicht nötig; das Ergebnis wird stets als PNG
gespeichert. Die Katalog-Daten lassen sich als JSON-Datei
exportieren und wieder importieren. Zusätzliche Suchpfade (z. B.
eigene Plugin-Sammlungen) lassen sich in den Einstellungen
hinterlegen.

> Der WebP- und TIFF-Import erfordert die Qt-Bildformat-Plugins
> (Debian/Ubuntu-Paket `qt6-image-formats-plugins`; das Debian-
> Paket installiert es automatisch als Empfehlung mit).

### Log-Reiter

Das Log ist sitzungsübergreifend: Jede Meldung wird sofort in
`~/.local/share/vstcatplus/logbuch.json` gespeichert und beim
Programmstart wieder geladen (Eintragsgrenze 5000). Meldungen tragen
Datum und Uhrzeit, die neueste steht oben. Im Modus **Fortgeschritten**:
vollständige `yabridgectl`-Ausgabe, Suche und Level-/Quell-Filter,
Export als Textdatei. Überschreitet das Log beim Start **1,5 MB**,
wird es mit Zeitstempel gesichert, geleert und der Nutzer im Dialog
darauf hingewiesen.

### Einstellungen

- Standard-Modus beim Start (Einfach/Fortgeschritten)
- Theme: Hell / Dunkel / Wie im System
- Sprache: System / Deutsch / English / Français / Español
  (wirksam beim nächsten Programmstart)
- Zusammenfassung der Installationsprüfung, Update-Hinweis (nur mit
  Internetverbindung)
- yabridgectl-Ordner, Bestätigung vor jedem yabridgectl-Lauf (nur im
  Modus Fortgeschritten)
- Zusatzpfade für den Katalog, Katalog-Datendatei, Import/Export

## Sprachen

Die Quellsprache der GUI ist **Englisch**; jeder sichtbare String ist
in eine Übersetzungsfunktion gehüllt. Sprachpacks sind einfache
JSON-Dateien in `vstcatplus/i18n/`:

- `de.json`, `en.json` – kuratiert
- `fr.json`, `es.json` – maschinell übersetzt; ein Gegenlesen durch
  Muttersprachler ist willkommen

Die Einstellung steht im Reiter **Einstellungen** und wirkt beim
nächsten Programmstart. Fallback-Kette: gewählte Sprache →
Systemsprache → Englisch. Ein defektes oder fehlendes Pack blockiert
das Programm nie.

**Sprache hinzufügen:** Pack kopieren, Werte übersetzen (Platzhalter
wie `{quelle}` intakt lassen), dann `UNTERSTUETZT` in
`vstcatplus/core/i18n.py` und die Combobox in
`vstcatplus/ui/einstellungen.py` erweitern. In Dateien gespeicherte
Datenwerte bleiben aus Kompatibilitätsgründen deutsch (`einfach`,
`hell`, `gebridgt (Wine)` …); jedes Pack bildet sie zusätzlich auf
ihre Anzeigeform ab.

## Tests (ohne PyQt6 lauffähig)

```bash
python3 -m unittest discover -s tests -v
```

Alle Kernlogik-Tests laufen gegen `tests/mock_yabridgectl` – kein
echtes yabridge, keine GUI nötig.

## Systemgrenzen (bewusst)

- Nur `yabridgectl`-Aufrufe, yabridge-eigene Dateien und die
  GUI-eigenen Datendateien:
  - Katalog: `~/.local/share/vstcatplus/katalog.json`
  - Log: `~/.local/share/vstcatplus/logbuch.json`
    (Sicherungen: `logbuch-<Zeitstempel>.json` im selben Ordner)
  - Einstellungen: `~/.config/vstcatplus/einstellungen.json`
- Kein Root, keine Paketverwaltung, kein Prefix-Anlegen, keine
  Runtimes
- Log-Schreibfehler blockieren das Programm nie (stiller Fallback);
  defekte Datendateien führen zu leerem Start statt Absturz
- Die Installation der Windows-Plugins selbst (Installer,
  Wine-Konfiguration, Prefix-Pflege) bleibt vollständig Aufgabe des
  Users: Das GUI wählt nur das Verzeichnis, in das das Plugin
  installiert wurde, und verwaltet Einbinden/Synchronisieren.

## Struktur

```
vstcatplus/core/   Kernlogik (PyQt6-frei, getestet)
vstcatplus/ui/     Qt-Oberfläche (Hauptfenster, Yabridge, Katalog, Log, Einstellungen, Themes)
vstcatplus/i18n/   Sprachpacks (JSON)
vstcatplus/assets/ Logo (256×256, transparent)
tests/             Unittests + mock_yabridgectl
preflight.sh       Startprüfung Python/PyQt6 mit Distro-Hinweisen
```

## Offene Punkte (nächste Iterationen)

- Katalog-Metadaten-Umfang (z. B. Hersteller, Website)
- Kontextmenüs, sortierbare Ziel-Spalten
- Bridge-Auswahl (yabridge / vstbridge) – Entscheidung bewusst
  zurückgestellt

---
*Version 0.9.2 (07.12.2026)*
