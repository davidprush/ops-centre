#!/bin/zsh
# Build "Ops Web.app" 0.13.3 on BotMachine: swiftc (Xcode toolchain), then ad-hoc sign and verify.
# Usage: build-helper.zsh <out dir>   -> <out dir>/Ops Web.app
set -e -o pipefail
here=${0:A:h}
out=${1:?usage: build-helper.zsh <out dir>}
app="$out/Ops Web.app"
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
/usr/bin/xcrun swiftc -O -swift-version 5 -target arm64-apple-macos14.0 \
  -o "$app/Contents/MacOS/ops-web-launch" "$here/main.swift"
/bin/cp "$here/Info.plist" "$app/Contents/Info.plist"
print -rn -- 'APPL????' > "$app/Contents/PkgInfo"
/bin/cp "$here/../ops-app/icon/AppIcon.icns" "$app/Contents/Resources/AppIcon.icns"
/usr/bin/plutil -lint "$app/Contents/Info.plist"
/usr/bin/codesign --force --deep --sign - "$app"
/usr/bin/codesign --verify --deep --strict --verbose=2 "$app"
/usr/bin/codesign -dv "$app" 2>&1 | /usr/bin/grep -E 'Identifier|Signature|Format'
print -r -- "built $app"
