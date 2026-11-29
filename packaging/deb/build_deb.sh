#!/bin/sh
# Build the Debian package (.deb) for vstCAT+.
# Usage:  ./packaging/deb/build_deb.sh
# Output: build/vstcatplus_<version>-1_all.deb
#
# The .deb is a build product and deliberately does NOT live in the
# repository or the source zip. The build/ directory is gitignored.
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu

PROJEKT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
VERSION=$(sed -n 's/^version = "\(.*\)"/\1/p' "$PROJEKT/pyproject.toml")
PAKET_VERSION="${VERSION}-1"
WURZEL="$PROJEKT/build/deb-root"
DEB="$PROJEKT/build/vstcatplus_${PAKET_VERSION}_all.deb"

rm -rf "$WURZEL"
mkdir -p "$WURZEL/DEBIAN" \
         "$WURZEL/usr/lib/python3/dist-packages" \
         "$WURZEL/usr/bin" \
         "$WURZEL/usr/share/applications" \
         "$WURZEL/usr/share/icons/hicolor/256x256/apps" \
         "$WURZEL/usr/share/doc/vstcatplus"

# 1) Python package
cp -r "$PROJEKT/vstcatplus" \
      "$WURZEL/usr/lib/python3/dist-packages/vstcatplus"
find "$WURZEL/usr/lib/python3/dist-packages/vstcatplus" \
     -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
find "$WURZEL/usr/lib/python3/dist-packages/vstcatplus" \
     -name "*.pyc" -delete
# The screenshot is documentation for the repository/README only;
# it stays out of the system package (the logo stays in: icon).
rm -f "$WURZEL/usr/lib/python3/dist-packages/vstcatplus/assets/screenshot.png"

# 2) Launcher
cat > "$WURZEL/usr/bin/vstcatplus" <<'WRAPPER'
#!/bin/sh
exec python3 -m vstcatplus.main "$@"
WRAPPER
chmod 755 "$WURZEL/usr/bin/vstcatplus"

# 3) Desktop entry + icon
cp "$PROJEKT/packaging/deb/vstcatplus.desktop" \
   "$WURZEL/usr/share/applications/vstcatplus.desktop"
cp "$PROJEKT/vstcatplus/assets/logo.png" \
   "$WURZEL/usr/share/icons/hicolor/256x256/apps/vstcatplus.png"

# 4) Copyright
cp "$PROJEKT/packaging/deb/copyright" \
   "$WURZEL/usr/share/doc/vstcatplus/copyright"

# 5) Control file with the version from pyproject.toml
sed "s/^Version: .*/Version: $PAKET_VERSION/" \
    "$PROJEKT/packaging/deb/control" > "$WURZEL/DEBIAN/control"

# Permissions: everything regular 644, directories 755,
# the launcher keeps 755 (set above).
find "$WURZEL" -type d -exec chmod 755 {} +
find "$WURZEL" -type f -exec chmod 644 {} +
chmod 755 "$WURZEL/usr/bin/vstcatplus"

# 6) Build
mkdir -p "$PROJEKT/build"
dpkg-deb --root-owner-group --build "$WURZEL" "$DEB"
echo "Fertig: $DEB"
