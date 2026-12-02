#!/bin/zsh
# Build Ops.app 0.11.3 on BotMachine: swiftc (Xcode toolchain), then ad-hoc sign and verify.
# Usage: build-app.zsh <out dir>   -> <out dir>/Ops.app
set -e -o pipefail
here=${0:A:h}
out=${1:?usage: build-app.zsh <out dir>}
app=$out/Ops.app
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
/usr/bin/xcrun swiftc -O -swift-version 5 -target arm64-apple-macos14.0 -framework AppKit -framework WebKit \
  -o "$app/Contents/MacOS/Ops" "$here/main.swift"
/bin/cp "$here/Info.plist" "$app/Contents/Info.plist"
print -rn -- 'APPL????' > "$app/Contents/PkgInfo"
icon_dir=$here/icon
/bin/cp "$icon_dir/AppIcon.icns" "$app/Contents/Resources/AppIcon.icns"
/bin/cp "$icon_dir/Assets.car" "$app/Contents/Resources/Assets.car"
/usr/bin/plutil -lint "$app/Contents/Info.plist"
/usr/bin/codesign --force --deep --sign - "$app"
/usr/bin/codesign --verify --deep --strict --verbose=2 "$app"
/usr/bin/codesign -dv "$app" 2>&1 | /usr/bin/grep -E 'Identifier|Signature|Format'
print -r -- "built $app"
