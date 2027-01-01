#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
out="$PWD/dist/macOS"
mkdir -p "$out" build/macOS/cache
python3 macOS/Icon.py
iconutil -c icns build/macOS/MatrixRain.iconset -o build/macOS/MatrixRain.icns
common=(macOS/{Settings,Glyphs,Renderer,Preferences,Coverage}.swift)
flags=(-O -target arm64-apple-macosx27.0 -module-cache-path build/macOS/cache -parse-as-library)

bundle() {
    local suffix=$1 type=$2 target=$3 principal=$4
    shift 4
    local contents="$out/Matrix Rain.$suffix/Contents"
    mkdir -p "$contents"/{MacOS,Resources}
    cat > "$contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIconFile</key><string>MatrixRain.icns</string>
<key>CFBundleExecutable</key><string>MatrixRain</string>
<key>CFBundleIdentifier</key><string>io.github.feenx.MatrixRain.$target</string>
<key>CFBundleName</key><string>Matrix Rain</string>
<key>CFBundlePackageType</key><string>$type</string>
<key>CFBundleShortVersionString</key><string>1.0.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>27.0</string>
<key>NSPrincipalClass</key><string>$principal</string>
</dict></plist>
PLIST
    if [[ $suffix == app ]]; then
        plutil -insert LSUIElement -bool YES "$contents/Info.plist"
    fi
    cp build/macOS/MatrixRain.icns "$contents/Resources/MatrixRain.icns"
    cp macOS/Rain.metal "$contents/Resources/"
    swiftc "${flags[@]}" -module-name "Rain$target" "${common[@]}" "macOS/$target.swift" "$@" -o "$contents/MacOS/MatrixRain"
    codesign --force --sign - --options runtime "$contents/.."
    codesign --verify --strict "$contents/.."
}
bundle app APPL Wallpaper NSApplication
bundle saver BNDL Saver MatrixRainSaver -Xlinker -bundle
