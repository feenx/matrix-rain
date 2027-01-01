# Matrix Rain

For Apple silicon Macs running macOS 27 or newer, see the [Mac build and installation guide](macOS/README.md).

A live Windows wallpaper and screen saver. Direct3D 11 draws four layers of green code behind the desktop icons. The characters stay on a fixed grid while light travels down each column. The animation is generated on the GPU and works offline.

- Each display gets a native-resolution surface. HDR displays use FP16 scRGB when Windows HDR is enabled. Other displays use sRGB.
- Separate wallpaper and screen saver dialogs include live previews, adjustable speed, brightness, frame rate, HDR highlights, text size and density.
- Resolution profiles cover 1080p, 1440p, ultrawide and 4K. The wallpaper can pause on each covered monitor independently.
- The wallpaper has no tray icon or on-screen controls. The screen saver exits on input.

## Download a Windows build

Open [Windows build](https://github.com/feenx/matrix-rain/actions/workflows/windows.yml), choose a successful run and download an artifact. Extract it to a permanent location. Windows 11 x64 and a Direct3D 11 GPU are recommended.

| Artifact | Start wallpaper | Open wallpaper settings | Screen saver |
| --- | --- | --- | --- |
| `MatrixRain-standalone-x64` | `MatrixRain.exe` | `MatrixRain.exe --settings` | `Matrix Rain.scr` |
| `MatrixRain-portable-x64` | `runtime\Scripts\MatrixRain.exe` | `runtime\Scripts\MatrixRainSettings.exe` | `runtime\Scripts\Matrix Rain.scr` |

The standalone executable is built with PyInstaller and is unsigned. Windows Smart App Control can block new unsigned binaries. The portable build keeps the original signed Python runtime and Conda GUI launchers alongside the application source. Keep its folders together. Neither build requires installing Python.

On first launch, Matrix Rain creates a glyph texture using locally installed fonts. MS Gothic provides Japanese characters. If it is unavailable, the app uses Latin characters and digits. After installing Japanese fonts, close Matrix Rain and remove `glyphs-v1.bin` from the settings folder to regenerate it.

## Set up Windows

1. Run the wallpaper executable. Only one instance runs per Windows session. Close any other live wallpaper software first.
2. For launch at sign-in, put a shortcut to the wallpaper executable in `shell:startup`. To add **Matrix Rain Settings** to Start, put a settings shortcut in `shell:programs`. For the standalone build, append ` --settings` after the quoted executable path in the shortcut target.
3. Right-click the screen saver file and choose **Install**. In Windows Screen Saver Settings, select **Matrix Rain**, set the wait time and choose **Settings** to adjust the rain. Keep the file in place.
4. Save changes with **OK**. The wallpaper picks them up within a few seconds. Copying the other mode's settings is a one-time operation.

Preferences are stored in `%LOCALAPPDATA%\MatrixRain`. Wallpaper settings use `settings.json`, while the screen saver uses `screen-saver.json`. To stop auto-start, remove the wallpaper shortcut from `shell:startup` and sign out. Select a different screen saver in Windows separately.

## Build and test

Use PowerShell on Windows with 64-bit Python 3.14. Run from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe src\app.py --self-test
.\.venv\Scripts\python.exe tools\build.py
```

The packages appear in `dist\standalone` and `dist\portable`. Pass `--only portable` to skip PyInstaller or `--only standalone` to skip downloading the portable runtime. For development, use `python src\app.py` and `python src\app.py --settings`.

The self-test uses a temporary settings directory and the Windows software rasterizer (WARP). It checks preference isolation, screen saver switches, shader compilation, frame changes and SDR/HDR output without attaching to Explorer. Actual desktop placement and physical HDR output require a Windows desktop and compatible display. Explorer's wallpaper window layout can change between Windows versions.

## Components

The portable build verifies SHA-256 checksums for [CPython 3.14.11](https://www.python.org/downloads/release/python-31411/) and the [Conda GUI launcher](https://github.com/conda/conda-launchers/releases/tag/24.7.1-5). Their licenses ship with the package. The app generates its icon and glyph texture locally. No font files, user settings or runtime binaries are tracked in Git.
