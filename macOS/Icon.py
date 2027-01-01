"""Reuse the Windows icon generator in an isolated build tree."""
import runpy
import shutil
from pathlib import Path

root = Path("build/macOS")
(root / "tools").mkdir(exist_ok=True)
(root / "src").mkdir(exist_ok=True)
generator = shutil.copy("tools/icon.py", root / "tools")
make = runpy.run_path(generator)["make"]
icons = root / "MatrixRain.iconset"
icons.mkdir(exist_ok=True)
for size in (16, 32, 128, 256, 512):
    for suffix, scale in (("", 1), ("@2x", 2)):
        path = icons / f"icon_{size}x{size}{suffix}.png"
        if not path.exists() or path.stat().st_mtime < Path("tools/icon.py").stat().st_mtime:
            path.write_bytes(make(size * scale))
