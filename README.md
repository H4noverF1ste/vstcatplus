# yabridge GUI – Prototyp (Iteration 2)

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

Ohne installiertes yabridge erscheint beim Start eine geführte Abfrage:
installiert? → Binary/Ordner wählen (inkl. Hinweis auf Systemverzeichnisse)
→ sonst Installationsangebot (Arch: AUR-Hinweis; sonst: GitHub-Release
nach `~/.local/share/yabridge`, nur nach Bestätigung).

## Tests (ohne PyQt6 lauffähig)

```bash
python3 -m unittest discover -s tests -v
```

Alle Kernlogik-Tests laufen gegen `tests/mock_yabridgectl`;
kein echtes yabridge, keine GUI nötig.

## Systemgrenzen (bewusst)

- Nur `yabridgectl`-Aufrufe, yabridge-eigene Dateien und die
  GUI-eigene Katalog-Datendatei (`~/.local/share/vstcatplus/katalog.json`)
- Kein Root, keine Paketverwaltung, kein Prefix-Anlegen, keine Runtimes
- Einstellungen: `~/.config/vstcatplus/einstellungen.json`

## Struktur

```
vstcatplus/core/   Kernlogik (PyQt6-frei, getestet)
vstcatplus/ui/     Qt-Oberfläche (Hauptfenster, Yabridge, Katalog, Log, Einstellungen, Themes)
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
