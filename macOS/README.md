# Matrix Rain for macOS

The app and screen saver target Apple silicon on macOS 27 or later. Both use a shared Swift renderer and compile the bundled Metal shader at runtime. The wallpaper runs in a background app with a click-through window on each display. The screen saver runs in the macOS screen saver host.

## Local builds

Use Xcode 27 with the macOS 27 SDK, Python 3 for the icon generator, and an active Mac desktop session with Metal access. Run these commands from the repository root. Each command builds its own prerequisites.

- `macOS/build.sh` creates ad hoc signed bundles in `dist/macOS`.
- `macOS/test.sh` builds the bundles and runs the checks on the local GPU. It writes a deterministic 1080p frame to `build/macOS/preview.png`.
- `macOS/package.sh --development` also builds and verifies `dist/MatrixRain-development.dmg`. This image is for testing on the build Mac. It lacks Developer ID signing and notarization.

See [installation and removal](Install.txt). Neither component needs Python or Xcode at runtime. The build reuses the Windows icon generator in a separate build directory.

## Local release

Install a valid Developer ID Application identity with its private key in Keychain. Use the interactive prompts in `notarytool` to store credentials for the Apple Developer team. Keep secrets out of the repository.

```sh
security find-identity -v -p codesigning
xcrun notarytool store-credentials MatrixRain
export SIGN_IDENTITY="Developer ID Application: Your Name (TEAMID)"
export NOTARY_PROFILE=MatrixRain
macOS/package.sh --release
```

Replace the example identity with the exact name from Keychain. The release script signs copies of both bundles, signs the image, submits the DMG to Apple, staples and validates the ticket, checks Gatekeeper and verifies the checksum. It writes `dist/MatrixRain.dmg` only after these checks pass. It does not publish the image.

## Acceptance checks

Record the OS, display types, scaling and results for each run. The automated tests use isolated preferences and a test host. They do not change login items or the selected screen saver.

1. Launch the wallpaper. Click and drag Finder icons, switch Spaces, and enter and leave full screen. Reopen the app and confirm that a single settings window appears. Quit and check the desktop is restored. With the app closed, preview the installed saver in System Settings, wait for real idle activation and dismiss it with input. Repeat with the wallpaper running.
2. Compare motion, glyphs, density and glow against Windows at the same settings and dimensions. The preview PNG uses seed 781 at one second. Font outlines vary by platform.
3. Test a standard and an HDR display together. Cover one display completely, uncover it and check that only its clock froze. Compare partial, translucent and maximized windows. Repeat with auto-pause off. Try sleep, wake, disconnect and reconnect. Check brightness changes in both modes. The renderer uses a nominal 100-nit reference and limits highlight gain to available display headroom. The slider is a target, not a physical brightness measurement. Coverage uses window geometry and occlusion, so a transparent interior can produce a false pause.
4. Change each profile, cancel, save, restart and copy in both directions. Confirm the other mode stays independent, including across the real screen saver host. Hide the icon and reopen the app to restore it. Test login with launch enabled and disabled.
5. Install from the downloaded release DMG on a clean Mac. Eject the image, run both modes, remove each independently and confirm normal desktop behavior returns.
