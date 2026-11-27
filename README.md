# vstCAT+ – Plugin Katalog für Linux mit integriertem yabridge GUI

Grafisches Frontend für [yabridge](https://github.com/robbert-vdh/yabridge)
/ `yabridgectl` unter Linux. Zwei Säulen:

1. **Yabridge:** Zwei-Fenster-Commander (links Quelle, rechts Ziel,
   Mitte Aktionen) als Wrapper um `yabridgectl` – ohne eigene Audio-Logik.
2. **Katalog:** Plugin-Bibliothek über **alle** installierten Plugins
   (native VST2/VST3/CLAP/LV2 + gebridgte Windows-Plugins) mit
   Herkunfts-Kennzeichnung, Notizen und Tags in einer GUI-eigenen Datendatei.

Modi: **Einfach** (grüner Akzent) und **Fortgeschritten** (blauer Akzent),
jederzeit umschaltbar. Themes: **Hell** und **Dunkel**.

## Voraussetzungen

| Komponente | Minimum | Hinweis |
|---|---|---|
| Python | 3.10 | |
| PyQt6 | 6.2 | Distro-Paket empfohlen (`python3-pyqt6`) |
| yabridge | 5.0 | Update-Prüfung gegen GitHub-Releases |
| Wine | – | bewusst NICHT Teil von GUI/Startprüfung (Usersache, Festlegung 26.11.2026) |

## Start

```bash
./preflight.sh        # prüft Python/PyQt6 (mit Distro-Kurzanleitung) und startet
```

oder direkt: `python3 -m vstcatplus.main`

**Start-Ablauf (ab 0.7.2):** Zuerst erscheint für frühestens
3 Sekunden das vstCAT+-Logo als transparenter Splash, zentriert auf dem
**Primärmonitor** (auch bei Mehrmonitor-Setups). Daraufhin öffnet sich das
Anwendungsfenster **maximiert** (mit Titelleiste, keine Vollbildmaske).

Ohne installiertes yabridge erscheint beim Start eine geführte Abfrage:
installiert? → Binary/Ordner wählen (inkl. Hinweis auf Systemverzeichnisse)
→ sonst Installationsangebot (Arch: AUR-Hinweis; sonst: GitHub-Release
nach `~/.local/share/yabridge`, nur nach Bestätigung).

## Log (fortlaufend, ab 0.7.2)

Das Log ist **sitzungsübergreifend**: Jede Meldung wird sofort in
`~/.local/share/vstcatplus/logbuch.json` gespeichert und beim Programmstart
wieder geladen (Eintragsgrenze 5000). Jeder Start markiert sich mit
„Sitzung gestartet". Meldungen tragen **Datum und Uhrzeit**
(`TT.MM.JJJJ HH:MM:SS`), die **neueste steht oben**; zu älteren Einträgen
wird gescrollt. Export als Textdatei im Modus Fortgeschritten.

**Größen-Regel:** Überschreitet die Log-Datei beim Start **1,5 MB**,
wird sie mit Zeitstempel gesichert (`logbuch-YYYYMMDD-HHMMSS.json`),
geleert, und der Nutzer wird im Dialog darauf hingewiesen.

## Tests (ohne PyQt6 lauffähig)

```bash
python3 -m unittest discover -s tests -v
```

Alle Kernlogik-Tests laufen gegen `tests/mock_yabridgectl`;
kein echtes yabridge, keine GUI nötig.

## Systemgrenzen (bewusst)

- Nur `yabridgectl`-Aufrufe, yabridge-eigene Dateien und die
  GUI-eigenen Datendateien:
  - Katalog: `~/.local/share/vstcatplus/katalog.json`
  - Log: `~/.local/share/vstcatplus/logbuch.json`
    (Sicherungen: `logbuch-<Zeitstempel>.json` im selben Ordner)
  - Einstellungen: `~/.config/vstcatplus/einstellungen.json`
- Kein Root, keine Paketverwaltung, kein Prefix-Anlegen, keine Runtimes
- Log-Schreibfehler blockieren das Programm nie (stiller Fallback);
  defekte Datendateien führen zu leerem Start statt Absturz

## Struktur

```
vstcatplus/core/   Kernlogik (PyQt6-frei, getestet)
vstcatplus/ui/     Qt-Oberfläche (Hauptfenster, Yabridge, Katalog, Log, Einstellungen, Themes)
vstcatplus/assets/ Logo (256×256, transparent)
tests/               Unittests + mock_yabridgectl
preflight.sh         Startprüfung Python/PyQt6 mit Distro-Hinweisen
```

## Konzeptabgrenzung (25.11.2026)

Die Installation der Windows-Plugins (Installer, Wine-Konfiguration,
Prefix-Pflege) obliegt vollständig dem User. Das GUI ist reine
yabridgectl-Oberfläche: Es wählt nur das Verzeichnis, in das der User
das Plugin installiert hat, und verwaltet das Einbinden/Synchronisieren.

## Offene Punkte (nächste Iterationen)

- Katalog-Metadaten-Umfang (z. B. Hersteller, Website)
- Rechteklick-Kontextmenüs, Zielspalten-Sortierung
- Bridge-Auswahl (yabridge / vstbridge) – strategisch erörtert am
  27.11.2026, Entscheidung bewusst zurückgestellt; Projekt-Level-
  Beobachtung läuft separat (kein Programm-Bestandteil)

---
*Stand: Version 0.7.2.2 (27.11.2026)*
