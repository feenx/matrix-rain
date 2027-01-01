"""Headless Windows checks. Run via app.py --self-test."""
import struct


def check_build():
    from display import init, Display
    from preferences import DESKTOP, SAVE, load, save
    from renderer import Engine, Surface
    from saver import arguments
    import options, wallpaper, settings_dialog

    init()
    if arguments(['/c:0'])[0] != 'c' or arguments(['/s'])[0] != 's':
        raise RuntimeError("Invalid screen saver argument handling")
    cfg = load(DESKTOP)
    cfg.update(speed=.75, size_4k=.50, pause_when_covered=False)
    save(cfg, DESKTOP)
    if load(DESKTOP) != cfg or load(SAVE)['speed'] != 1.0 or SAVE.exists():
        raise RuntimeError("Preferences are not independent")

    engine = Engine(software=True)
    try:
        for hdr in (False, True):
            screen = Display("offscreen", (0, 0, 640, 360), (), hdr,
                             240 if hdr else 80, 600 if hdr else 270, 10 if hdr else 8)
            surface = Surface(engine, screen, 781, settings=cfg)
            try:
                surface.render(12.6)
                first = surface.readback()
                surface.render(13.3)
                second = surface.readback()
                if first == second:
                    raise RuntimeError("No motion across samples")
                if hdr:
                    green = max(x[0] for x in struct.iter_unpack('<2x e 4x', first))
                    if green <= 1.0:
                        raise RuntimeError("No extended-range HDR signal")
                elif max(first[1::4]) < 128:
                    raise RuntimeError("SDR image is too dim")
            finally:
                surface.close()
    finally:
        engine.close()
