"""Command line shared by the standalone executable and portable launchers."""
import os
from pathlib import Path
import sys
import tempfile
import traceback


def run(args, mode=None):
    if args == ["--self-test"]:
        # A CI run must never change the user's wallpaper, settings or startup.
        with tempfile.TemporaryDirectory() as scratch:
            os.environ["LOCALAPPDATA"] = scratch
            from diagnostics import check_build
            check_build()
        return

    if mode == "saver" or Path(sys.executable).suffix.lower() == ".scr":
        from saver import entry
        entry()
    elif mode == "settings" or args == ["--settings"]:
        from settings_dialog import main
        main()
    elif not args:
        from wallpaper import main
        main()
    else:
        raise SystemExit("Expected --settings, --self-test or no arguments.")


def launch(mode=None):
    try:
        run(sys.argv[1:], mode)
    except Exception:
        if sys.stderr:
            traceback.print_exc()
        if "--self-test" not in sys.argv:
            from preferences import ROOT
            (ROOT / "last-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        raise SystemExit(1)


if __name__ == "__main__":
    launch()
