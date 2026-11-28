#!/bin/bash
# Version: 0.8.3.1 (vergeben von Dirk Arnicke, 28.11.2026)
# Preflight: checks Python 3 and PyQt6 before the GUI starts (Dirk's
# preference). Without PyQt6 there is no window for a dialog
# (chicken-and-egg problem), hence this check with a short distro guide.
# Runs before Python/i18n is available, so its messages are English.
set -u

MIN_PYTHON="3.10"

fehler=0

# --- Python 3 -------------------------------------------------------------
if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 not found."
  echo "  Installation: see the hints below."
  fehler=1
else
  version_ok=$(python3 - <<'PY'
import sys
print("ok" if sys.version_info >= (3, 10) else "alt")
PY
)
  if [ "$version_ok" = "alt" ]; then
    echo "ERROR: Python $MIN_PYTHON or newer required (found: $(python3 -V))."
    fehler=1
  else
    echo "OK: $(python3 -V)"
  fi
fi

# --- PyQt6 ----------------------------------------------------------------
if [ "$fehler" = "0" ]; then
  if python3 -c "import PyQt6" >/dev/null 2>&1; then
    echo "OK: PyQt6 available"
  else
    echo "ERROR: PyQt6 missing."
    fehler=1
  fi
fi

# --- Short distro guide (only on failure) --------------------------------
if [ "$fehler" != "0" ]; then
  ID=""
  if [ -r /etc/os-release ]; then
    # shellcheck disable=SC1091
    . /etc/os-release
  fi
  echo
  echo "Quick guide:"
  case "${ID:-}" in
    arch)
      echo "  sudo pacman -S python python-pyqt6"
      echo "  (alternative: python-pip && pip install --user PyQt6)" ;;
    fedora)
      echo "  sudo dnf install python3 python3-qt6" ;;
    debian|ubuntu)
      echo "  sudo apt install python3 python3-pyqt6"
      echo "  (alternative: sudo apt install python3-pip && pip install --user PyQt6)" ;;
    *)
      echo "  General way via pip:"
      echo "    python3 -m pip install --user PyQt6" ;;
  esac
  exit 1
fi

# --- Start ----------------------------------------------------------------
echo "Preflight passed - starting vstCAT+ ..."
cd "$(dirname "$0")"
exec python3 -m vstcatplus.main
