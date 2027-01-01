#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
case ${1:-} in
    --development) name=MatrixRain-development ;;
    --release)
        name=MatrixRain
        : "${SIGN_IDENTITY:?Set SIGN_IDENTITY to the full Developer ID Application identity}"
        : "${NOTARY_PROFILE:?Set NOTARY_PROFILE to a notarytool Keychain profile name}"
        [[ $SIGN_IDENTITY == "Developer ID Application: "* ]] || exit 1
        security find-identity -v -p codesigning | grep -F "\"$SIGN_IDENTITY\"" >/dev/null || {
            echo "No valid matching Developer ID Application identity in Keychain." >&2
            exit 1
        }
        ;;
    *) echo "Usage: macOS/package.sh --development | --release" >&2; exit 2 ;;
esac

macOS/test.sh
stage=$(mktemp -d "$PWD/build/macOS/package.XXXXXXXX")
mkdir "$stage/image"
for suffix in app saver; do
    bundle="$stage/image/Matrix Rain.$suffix"
    ditto "dist/macOS/Matrix Rain.$suffix" "$bundle"
    if [[ $1 == --release ]]; then
        codesign --force --timestamp --options runtime --sign "$SIGN_IDENTITY" "$bundle"
    fi
    codesign --verify --strict "$bundle"
done
ln -s /Applications "$stage/image/Applications"
cp macOS/Install.txt "$stage/image/"
image="$stage/$name.dmg"
hdiutil create -srcfolder "$stage/image" -volname "Matrix Rain" -format UDZO -fs HFS+ "$image"
if [[ $1 == --release ]]; then
    codesign --timestamp --sign "$SIGN_IDENTITY" "$image"
    codesign --verify --strict "$image"
    xcrun notarytool submit "$image" --keychain-profile "$NOTARY_PROFILE" --wait
    xcrun stapler staple "$image"
    xcrun stapler validate "$image"
    spctl --assess --type open --context context:primary-signature --verbose "$image"
fi
hdiutil verify "$image"
mv "$image" "dist/$name.dmg"
echo "Created dist/$name.dmg"
