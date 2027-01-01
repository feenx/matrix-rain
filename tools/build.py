"""Build Windows x64 packages. The portable package uses unmodified vendor launchers."""
from pathlib import Path
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent.parent
SRC, BUILD, DIST = (ROOT / name for name in ("src", "build", "dist"))
PYTHON = (
    "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip",
    "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
)
LAUNCHER = (
    "https://github.com/conda/conda-launchers/releases/download/24.7.1-5/gui-64-24.7.1-e8b2e36_gcc_5.exe",
    "1ebb2934a75dd3aa5845ec77f7c257a903dacfc3b77e1b893f61f8f281a7d9a9"
)
LICENSE = (
    "https://raw.githubusercontent.com/conda/conda-launchers/24.7.1-5/LICENSE",
    "6df75cebd33d62bc1e0e62ee6431c272aad9c07648853eed3c460ebf1a0c0488"
)


def dependency(spec):
    url, expected = spec
    path = BUILD / url.rsplit("/", 1)[1]
    if not path.is_file():
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError(f"Unexpected download checksum for {url}")
        path.write_bytes(data)
    elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise RuntimeError(f"Unexpected cached checksum for {path}")
    return path


def smoke(exe):
    print(f"Testing {exe.name}...", flush=True)
    subprocess.run([str(exe), "--self-test"], check=True, timeout=90)


def portable():
    out = DIST / "portable"
    runtime, scripts, src = out / "runtime", out / "runtime" / "Scripts", out / "src"
    scripts.mkdir(parents=True, exist_ok=True)
    src.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dependency(PYTHON)) as archive:
        archive.extractall(runtime)
    (runtime / "python314._pth").write_text("python314.zip\n.\n..\\src\n", encoding="ascii")
    for extension in ("*.py", "rain.hlsl", "MatrixRain.ico"):
        for item in SRC.glob(extension):
            shutil.copy2(item, src)
    launcher = dependency(LAUNCHER)
    shutil.copy2(dependency(LICENSE), scripts / "launcher-license.txt")
    shutil.copy2(ROOT / "README.md", out)
    for name, mode in (("MatrixRain.exe", None), ("MatrixRainSettings.exe", "settings"),
                       ("Matrix Rain.scr", "saver")):
        target = scripts / name
        shutil.copy2(launcher, target)
        (scripts / (target.stem + "-script.pyw")).write_text(
            f"from app import launch\nlaunch({mode!r})\n", encoding="utf-8"
        )
    # Keep interpreter caches out of the downloadable package.
    subprocess.run([str(runtime / "python.exe"), "-B", str(src / "app.py"), "--self-test"],
                   check=True, timeout=90)
    smoke(scripts / "MatrixRain.exe")


def standalone():
    out = DIST / "standalone"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile",
        "--windowed", "--noupx", "--name", "MatrixRain",
        "--distpath", str(out), "--specpath", str(BUILD), "--workpath", str(BUILD / "pyi"),
        "--icon", str(SRC / "MatrixRain.ico"),
        "--add-data", str(SRC / "MatrixRain.ico") + ";.",
        "--add-data", str(SRC / "rain.hlsl") + ";.",
        str(SRC / "app.py"),
    ], check=True)
    exe = out / "MatrixRain.exe"
    smoke(exe)
    shutil.copy2(exe, out / "Matrix Rain.scr")
    shutil.copy2(ROOT / "README.md", out)


if __name__ == "__main__":
    if os.name != "nt" or sys.maxsize < 2**32:
        raise SystemExit("Use Windows and 64-bit Python.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=["portable", "standalone"])
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    subprocess.run([sys.executable, str(ROOT / "tools" / "icon.py")], check=True)
    if args.only != "standalone":
        portable()
    if args.only != "portable":
        standalone()
