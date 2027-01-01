#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
macOS/build.sh
swiftc -O -target arm64-apple-macosx27.0 -module-cache-path build/macOS/cache -parse-as-library \
    macOS/{Tests,Settings,Glyphs,Renderer,Coverage}.swift -o build/macOS/tests
build/macOS/tests
