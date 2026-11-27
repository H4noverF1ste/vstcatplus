#!/bin/bash
# Version: 0.7.2.2 (vergeben von Dirk Arnicke, 27.11.2026)
# Preflight: prüft Python 3 und PyQt6, bevor die GUI startet (Dirks Präferenz).
# Ohne PyQt6 gibt es kein Fenster für einen Dialog (Huhn-Ei-Problem),
# daher dieser Check mit Distro-Kurzanleitung.
set -u

MIN_PYTHON="3.10"

fehler=0

# --- Python 3 -------------------------------------------------------------
if ! command -v python3 >/dev/null 2>&1; then
  echo "FEHLER: python3 nicht gefunden."
  echo "  Installation: siehe Hinweise unten."
  fehler=1
else
  version_ok=$(python3 - <<'PY'
import sys
print("ok" if sys.version_info >= (3, 10) else "alt")
PY
)
  if [ "$version_ok" = "alt" ]; then
    echo "FEHLER: Python $MIN_PYTHON oder neuer erforderlich (gefunden: $(python3 -V))."
    fehler=1
  else
    echo "OK: $(python3 -V)"
  fi
fi

# --- PyQt6 ----------------------------------------------------------------
if [ "$fehler" = "0" ]; then
  if python3 -c "import PyQt6" >/dev/null 2>&1; then
    echo "OK: PyQt6 verfügbar"
  else
    echo "FEHLER: PyQt6 fehlt."
    fehler=1
  fi
fi

# --- Distro-Kurzanleitung (nur im Fehlerfall) ----------------------------
if [ "$fehler" != "0" ]; then
  ID=""
  if [ -r /etc/os-release ]; then
    # shellcheck disable=SC1091
    . /etc/os-release
  fi
  echo
  echo "Kurzanleitung:"
  case "${ID:-}" in
    arch)
      echo "  sudo pacman -S python python-pyqt6"
      echo "  (alternativ: python-pip && pip install --user PyQt6)" ;;
    fedora)
      echo "  sudo dnf install python3 python3-qt6" ;;
    debian|ubuntu)
      echo "  sudo apt install python3 python3-pyqt6"
      echo "  (alternativ: sudo apt install python3-pip && pip install --user PyQt6)" ;;
    *)
      echo "  Allgemeiner Weg über pip:"
      echo "    python3 -m pip install --user PyQt6" ;;
  esac
  exit 1
fi

# --- Start ----------------------------------------------------------------
echo "Preflight bestanden – starte vstCAT+ …"
cd "$(dirname "$0")"
exec python3 -m vstcatplus.main
