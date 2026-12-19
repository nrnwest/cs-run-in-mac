#!/bin/sh
set -eu
app=${1:?"Вкажіть шлях до нового пакета Steam Wine.app"}
src=$(dirname "$0")
mkdir "$app"
mkdir "$app/Contents" "$app/Contents/MacOS" "$app/Contents/Resources"
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Steam Wine</string>
  <key>CFBundleDisplayName</key><string>Steam Wine</string>
  <key>CFBundleIdentifier</key><string>local.cs16.steam-wine</string>
  <key>CFBundleExecutable</key><string>SteamWine</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.1.4</string>
  <key>CFBundleVersion</key><string>14</string>
  <key>LSUIElement</key><true/>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
if [ "$#" -eq 3 ] || [ "$#" -eq 4 ]; then
    /usr/bin/plutil -insert SteamWineExecutable -string "$2" "$app/Contents/Info.plist"
    /usr/bin/plutil -insert SteamWinePrefix -string "$3" "$app/Contents/Info.plist"
fi
if [ "$#" -eq 4 ] && [ "$4" = "--fps-test" ]; then
    /usr/bin/plutil -replace CFBundleIdentifier -string local.cs16.steam-wine-fps "$app/Contents/Info.plist"
    /usr/bin/plutil -replace CFBundleDisplayName -string "Steam Wine FPS" "$app/Contents/Info.plist"
    /usr/bin/plutil -replace CFBundleName -string "Steam Wine FPS" "$app/Contents/Info.plist"
    set -- -D CS_FPS_TEST
elif [ "$#" -eq 4 ] && [ "$4" = "--cs2" ]; then
    /usr/bin/plutil -replace CFBundleIdentifier -string local.cs2.steam-wine "$app/Contents/Info.plist"
    /usr/bin/plutil -replace CFBundleDisplayName -string "CS2 Wine" "$app/Contents/Info.plist"
    /usr/bin/plutil -replace CFBundleName -string "CS2 Wine" "$app/Contents/Info.plist"
    set -- -D CS2_TEST
elif [ "$#" -eq 4 ] && [ "$4" = "--unified" ]; then
    /usr/bin/plutil -replace CFBundleIdentifier -string local.csmac.steam-unified "$app/Contents/Info.plist"
    set -- -D CS_UNIFIED
else
    set --
fi
icon=/Applications/Steam.app/Contents/Resources/Steam.icns
if [ -r "$icon" ]; then
    cp "$icon" "$app/Contents/Resources/Steam.icns"
    /usr/bin/plutil -insert CFBundleIconFile -string Steam.icns "$app/Contents/Info.plist"
fi
work=$(mktemp -d "${TMPDIR:-/tmp}/steam-wine.XXXXXXXX")
trap 'rm -f "$work/main.swift"; rmdir "$work"' EXIT
cp "$src/steam-app.swift" "$work/main.swift"
/usr/bin/swiftc -O "$@" -module-cache-path "${TMPDIR:-/tmp}/cs16-swift-$(id -u)" \
    "$work/main.swift" "$src/../launcher/Sources/CSMac/WineSession.swift" -o "$app/Contents/MacOS/SteamWine"
/usr/bin/codesign --sign - --timestamp=none "$app"
/usr/bin/codesign --verify --strict "$app"
