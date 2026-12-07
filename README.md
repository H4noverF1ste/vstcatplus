<p align="center">
  <img src="vstcatplus/assets/logo.png" alt="vstCAT+" width="256">
</p>

# vstCAT+ – Plugin catalog for Linux with integrated yabridge GUI

A graphical frontend for [yabridge](https://github.com/robbert-vdh/yabridge)
/ `yabridgectl` on Linux, plus a complete catalog of your installed
plugins.

[Deutsche Version: README-de.md](README-de.md)

If you make music on Linux and use plugins, this may sound
familiar: the number of plugins keeps growing, and at some point
you lose track. Maybe you would like to use the occasional
Windows VST plugin, but yabridge as a CLI tool is cumbersome,
with its sometimes long paths through Wine installations with
different prefixes and so on. This is where vstCAT+ comes in.

<p align="center">
  <img src="vstcatplus/assets/screenshot.png" alt="vstCAT+ catalog view (dark theme)" width="720">
</p>

## What vstCAT+ does

1. **Yabridge management:** a two-pane commander (source on the left,
   target on the right, actions in the middle) that wraps `yabridgectl`.
   A pure wrapper – no audio logic of its own, no Wine configuration.
2. **Plugin catalog:** a library across **all** installed plugins
   (native VST2/VST3/CLAP/LV2 plus bridged Windows plugins), each with
   an origin label, notes, tags and an image – stored in a GUI-owned
   data file.

Two modes, switchable at any time: **Simple** (green accent) with the
everyday workflow and **Advanced** (blue accent) with single steps,
options and filters. Themes: **Light**, **Dark** and **As in the
system**.

## Requirements

| Component | Minimum | Note |
|---|---|---|
| Python | 3.10 | |
| PyQt6 | 6.2 | distro package recommended (`python3-pyqt6`) |
| yabridge | 5.0 | update check against the GitHub releases |
| Wine | – | deliberately NOT part of the GUI/startup check (user's responsibility) |

## Starting

```bash
./preflight.sh        # checks Python/PyQt6 (with a short distro guide) and starts
```

or directly: `python3 -m vstcatplus.main`

**Startup:** the vstCAT+ logo appears as a transparent splash for at
least three seconds, centered on the **primary monitor** (also in
multi-monitor setups). The application window then opens
**maximized** (with title bar, not fullscreen).

**Without yabridge installed**, a guided dialog appears at startup:
Is it installed? → choose the binary/folder (including a note about
system directories) → otherwise an installation offer (Arch: AUR hint;
otherwise: GitHub release into `~/.local/share/yabridge`, only after
explicit confirmation). Downloads only ever come from the official
GitHub releases – never from yabridge.org (fake site).

### Desktop integration (optional)

To launch vstCAT+ from your application menu, copy the template
`vstcatplus.desktop` to `~/.local/share/applications/` and adjust
the three lines marked with `# ADJUST` to your checkout location
(`Exec`, `Path`, `Icon`). Takes effect at the next login.

### Installing as a Debian package (optional)

On Debian, Ubuntu, Mint and derivatives you can install vstCAT+ as
a system package. The packaging lives in `packaging/deb/`; one
command from the project root builds it:

```bash
./packaging/deb/build_deb.sh      # creates build/vstcatplus_<version>-1_all.deb
sudo apt install ./build/vstcatplus_<version>-1_all.deb
```

`apt` pulls in the dependencies (Python, PyQt6) from your distro's
repositories; yabridge is installed as a recommendation. The
application menu entry is registered automatically.

## Using the program

### Yabridge tab

- **Source (left, Windows side):** pick the folder that contains the
  `.dll`/`.vst3`/`.clap` files of an installed plugin. Double-clicking
  a found file selects its parent folder. The info line shows how many
  plugins were found; risky locations (home directory, yabridge
  locations) trigger a warning before anything is embedded.
- **Target (right, yabridge locations):** shows the linked plugins and
  their status. A selected plugin can be deactivated (blacklist +
  sync) – only this plugin's link is removed, nothing else.
- **Embed & synchronize (middle):** the everyday button – registers
  the source and runs sync in one go.
- **Advanced mode only:** single steps (register source via `add`,
  first `sync` for linking), the sync options `--prune`, `--verbose`,
  `--force`, `--no-verify`, and unregistering a source directory
  (`rm`).

### Catalog tab

All installed plugins in one table: name, format, origin (native vs.
bridged via Wine), bitness, notes, tags, image. Searchable by name,
vendor and tag; filterable by format, origin and tag. Notes and tags
are stored in the GUI's own data file and survive re-scans. Each
entry can carry a 72×72 image: picking a photo (PNG, JPG, WebP,
BMP, GIF or TIFF) opens the integrated crop & resize editor, so
no external image editing is needed; the cropped result is
always stored as PNG. The catalog data can be exported to and
re-imported from a JSON file. Additional search paths (e.g. your
own plugin collections) can be registered in the settings.

> WebP and TIFF import requires Qt's image format plugins
> (Debian/Ubuntu package `qt6-image-formats-plugins`; the Debian
> package installs it automatically as a recommendation).

### Log tab

The log spans sessions: every message is written to
`~/.local/share/vstcatplus/logbuch.json` immediately and reloaded at
startup (limit: 5000 entries). Messages carry date and time, the
newest one is on top. In **Advanced** mode: full `yabridgectl` output,
search and level/source filters, export as a text file. If the log
exceeds **1.5 MB** at startup, it is backed up with a timestamp,
emptied, and the user is informed via dialog.

### Settings

- Default mode at startup (Simple/Advanced)
- Theme: Light / Dark / As in the system
- Language: System / Deutsch / English / Français / Español
  (takes effect at the next program start)
- Installation check summary, update notice (only with an internet
  connection)
- yabridgectl binary folder, confirmation before every yabridgectl
  run (Advanced mode only)
- Extra paths for the catalog, catalog data file, import/export

## Languages

The GUI source language is **English**; every visible string is
wrapped in a translation function. Language packs are plain JSON
files in `vstcatplus/i18n/`:

- `de.json`, `en.json` – curated
- `fr.json`, `es.json` – machine-translated; native-speaker review is
  welcome

The setting lives in the **Settings** tab and takes effect after the
next program start. Fallback chain: chosen language → system language
→ English. A broken or missing pack never blocks the program.

**Adding a language:** copy a pack, translate the values (keep the
placeholders like `{quelle}` intact), then extend `UNTERSTUETZT` in
`vstcatplus/core/i18n.py` and the combo box in
`vstcatplus/ui/einstellungen.py`. Data values stored in files stay
German for compatibility (`einfach`, `hell`, `gebridgt (Wine)` …);
every pack also maps these to their display form.

## Tests (run without PyQt6)

```bash
python3 -m unittest discover -s tests -v
```

All core logic tests run against `tests/mock_yabridgectl` – no real
yabridge, no GUI required.

## System boundaries (deliberate)

- Only `yabridgectl` calls, yabridge's own files and the GUI's own
  data files:
  - catalog: `~/.local/share/vstcatplus/katalog.json`
  - log: `~/.local/share/vstcatplus/logbuch.json`
    (backups: `logbuch-<timestamp>.json` in the same folder)
  - settings: `~/.config/vstcatplus/einstellungen.json`
- No root, no package management, no prefix creation, no runtimes
- Log write errors never block the program (silent fallback); broken
  data files lead to an empty start instead of a crash
- Installing the Windows plugins themselves (installer, Wine
  configuration, prefix maintenance) is entirely the user's job: the
  GUI only picks the directory the plugin was installed into and
  manages embedding/synchronizing.

## Structure

```
vstcatplus/core/   core logic (PyQt6-free, tested)
vstcatplus/ui/     Qt interface (main window, yabridge, catalog, log, settings, themes)
vstcatplus/i18n/   language packs (JSON)
vstcatplus/assets/ logo (256×256, transparent)
tests/             unit tests + mock_yabridgectl
preflight.sh       startup check Python/PyQt6 with distro hints
```

## Open points (next iterations)

- Catalog metadata scope (e.g. vendor, website)
- Context menus, sortable target columns
- Bridge selection (yabridge / vstbridge) – decision deliberately
  postponed

---
*Version 0.9.2 (07.12.2026)*
