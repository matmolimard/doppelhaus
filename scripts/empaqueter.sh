#!/bin/bash
# Compile l'app et l'empaquette : build/DoppelHaus.app (+ build/DoppelHaus.zip à envoyer).
# À lancer sur un Mac Apple Silicon (outils en ligne de commande suffisent : xcode-select --install).
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(git describe --tags --always 2>/dev/null || echo dev)
( cd App && swift build -c release --arch arm64 )
BIN="$(cd App && swift build -c release --arch arm64 --show-bin-path)/DoppelHaus"
APP="build/DoppelHaus.app"
rm -rf "$APP" build/DoppelHaus.zip
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BIN" "$APP/Contents/MacOS/DoppelHaus"
cp -R moteur "$APP/Contents/Resources/moteur"
# icône : le SVG rendu aux tailles macOS, puis .icns
ICONSET="$(mktemp -d)/AppIcon.iconset"
swift icone/fabriquer.swift icone/doppelhaus.svg "$ICONSET"
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>DoppelHaus</string>
  <key>CFBundleDisplayName</key><string>DoppelHaus</string>
  <key>CFBundleIdentifier</key><string>fr.doppelhaus.app</string>
  <key>CFBundleExecutable</key><string>DoppelHaus</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>${VERSION}</string>
  <key>CFBundleVersion</key><string>${VERSION}</string>
  <key>LSMinimumSystemVersion</key><string>14.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSApplicationCategoryType</key><string>public.app-category.graphics-design</string>
</dict></plist>
PLIST
codesign --force --deep --sign - "$APP"     # signature ad hoc : pas de notarisation (voir README)
( cd build && ditto -c -k --keepParent "DoppelHaus.app" DoppelHaus.zip )
echo "OK : $APP ($VERSION) et build/DoppelHaus.zip"
