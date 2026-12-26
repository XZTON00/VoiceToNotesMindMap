"""Generate the white-on-transparent icon set into assets/icons.

Run from the project root:  python tools/generate_icons.py
Icons are white so Kivy can tint them to any theme color at runtime.
"""
from __future__ import annotations

import math
import os

from PIL import Image, ImageDraw

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "icons")
SIZE = 96
SS = 4  # supersampling factor
S = SIZE * SS
W = (255, 255, 255, 255)


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def u(v: float) -> float:
    """Convert a 0..96 coordinate into supersampled pixels."""
    return v * SS


def finish(img: Image.Image, name: str) -> None:
    img.resize((SIZE, SIZE), Image.LANCZOS).save(os.path.join(OUT_DIR, f"{name}.png"))


def line(d, pts, width=7):
    d.line([(u(x), u(y)) for x, y in pts], fill=W, width=int(u(width)), joint="curve")
    r = u(width) / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse([u(x) - r, u(y) - r, u(x) + r, u(y) + r], fill=W)


def icon_mic():
    img, d = canvas()
    d.rounded_rectangle([u(36), u(12), u(60), u(54)], radius=u(12), fill=W)
    d.arc([u(24), u(30), u(72), u(72)], 0, 180, fill=W, width=int(u(6)))
    line(d, [(48, 72), (48, 84)], 6)
    line(d, [(36, 84), (60, 84)], 6)
    finish(img, "mic")


def icon_record():
    img, d = canvas()
    d.ellipse([u(20), u(20), u(76), u(76)], fill=W)
    finish(img, "record")


def icon_stop():
    img, d = canvas()
    d.rounded_rectangle([u(22), u(22), u(74), u(74)], radius=u(8), fill=W)
    finish(img, "stop")


def icon_pause():
    img, d = canvas()
    d.rounded_rectangle([u(24), u(20), u(40), u(76)], radius=u(5), fill=W)
    d.rounded_rectangle([u(56), u(20), u(72), u(76)], radius=u(5), fill=W)
    finish(img, "pause")


def icon_play():
    img, d = canvas()
    d.polygon([(u(30), u(18)), (u(30), u(78)), (u(80), u(48))], fill=W)
    finish(img, "play")


def icon_search():
    img, d = canvas()
    d.ellipse([u(16), u(16), u(60), u(60)], outline=W, width=int(u(7)))
    line(d, [(54, 54), (80, 80)], 8)
    finish(img, "search")


def icon_settings():
    img, d = canvas()
    cx = cy = 48
    for i in range(8):
        a = math.radians(i * 45)
        px, py = math.cos(a), math.sin(a)
        nx, ny = -py, px
        r0, r1, hw = 26, 40, 6
        pts = [
            (cx + px * r0 + nx * hw, cy + py * r0 + ny * hw),
            (cx + px * r1 + nx * hw, cy + py * r1 + ny * hw),
            (cx + px * r1 - nx * hw, cy + py * r1 - ny * hw),
            (cx + px * r0 - nx * hw, cy + py * r0 - ny * hw),
        ]
        d.polygon([(u(x), u(y)) for x, y in pts], fill=W)
    d.ellipse([u(20), u(20), u(76), u(76)], fill=W)
    d.ellipse([u(36), u(36), u(60), u(60)], fill=(0, 0, 0, 0))
    finish(img, "settings")


def icon_plus():
    img, d = canvas()
    line(d, [(48, 18), (48, 78)], 9)
    line(d, [(18, 48), (78, 48)], 9)
    finish(img, "plus")


def icon_minus():
    img, d = canvas()
    line(d, [(18, 48), (78, 48)], 9)
    finish(img, "minus")


def icon_trash():
    img, d = canvas()
    d.rounded_rectangle([u(22), u(32), u(74), u(82)], radius=u(7), fill=W)
    line(d, [(16, 28), (80, 28)], 7)
    d.rounded_rectangle([u(36), u(14), u(60), u(26)], radius=u(5), outline=W, width=int(u(5)))
    for x in (38, 48, 58):
        d.line([(u(x), u(42)), (u(x), u(72))], fill=(0, 0, 0, 0), width=int(u(4)))
    finish(img, "trash")


def icon_star(filled=True):
    img, d = canvas()
    pts = []
    for i in range(10):
        r = 40 if i % 2 == 0 else 17
        a = math.radians(-90 + i * 36)
        pts.append((u(48 + r * math.cos(a)), u(50 + r * math.sin(a))))
    if filled:
        d.polygon(pts, fill=W)
    else:
        d.line(pts + [pts[0]], fill=W, width=int(u(5)), joint="curve")
    finish(img, "star" if filled else "star_outline")


def icon_pin():
    img, d = canvas()
    d.ellipse([u(28), u(10), u(68), u(50)], fill=W)
    d.polygon([(u(36), u(44)), (u(60), u(44)), (u(48), u(66))], fill=W)
    line(d, [(48, 62), (48, 88)], 6)
    finish(img, "pin")


def icon_folder():
    img, d = canvas()
    d.rounded_rectangle([u(10), u(22), u(40), u(40)], radius=u(6), fill=W)
    d.rounded_rectangle([u(10), u(30), u(86), u(78)], radius=u(8), fill=W)
    finish(img, "folder")


def icon_back():
    img, d = canvas()
    line(d, [(60, 16), (28, 48), (60, 80)], 9)
    finish(img, "back")


def icon_check():
    img, d = canvas()
    line(d, [(20, 50), (40, 70), (78, 26)], 9)
    finish(img, "check")


def icon_close():
    img, d = canvas()
    line(d, [(22, 22), (74, 74)], 9)
    line(d, [(74, 22), (22, 74)], 9)
    finish(img, "close")


def icon_menu():
    img, d = canvas()
    for y in (26, 48, 70):
        line(d, [(18, y), (78, y)], 8)
    finish(img, "menu")


def icon_mindmap():
    img, d = canvas()
    centre = (48, 48)
    outer = [(16, 20), (80, 22), (48, 82)]
    for p in outer:
        line(d, [centre, p], 5)
    d.ellipse([u(34), u(34), u(62), u(62)], fill=W)
    for x, y in outer:
        d.ellipse([u(x - 10), u(y - 10), u(x + 10), u(y + 10)], fill=W)
    finish(img, "mindmap")


def icon_export():
    img, d = canvas()
    line(d, [(48, 60), (48, 14)], 8)
    line(d, [(30, 32), (48, 14), (66, 32)], 8)
    line(d, [(20, 52), (20, 80), (76, 80), (76, 52)], 8)
    finish(img, "export")


def _curved_arrow(name: str, mirror: bool):
    img, d = canvas()
    d.arc([u(18), u(26), u(78), u(86)], 200, 360, fill=W, width=int(u(8)))
    d.polygon([(u(10), u(54)), (u(34), u(30)), (u(40), u(62))], fill=W)
    if mirror:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    finish(img, name)


def icon_copy():
    img, d = canvas()
    d.rounded_rectangle([u(30), u(30), u(78), u(82)], radius=u(8), outline=W, width=int(u(6)))
    d.rounded_rectangle([u(16), u(14), u(62), u(66)], radius=u(8), outline=W, width=int(u(6)))
    finish(img, "copy")


def icon_select_all():
    img, d = canvas()
    d.rounded_rectangle([u(16), u(16), u(80), u(80)], radius=u(8), outline=W, width=int(u(6)))
    line(d, [(32, 50), (44, 62), (66, 36)], 7)
    finish(img, "select_all")


def icon_layout():
    img, d = canvas()
    for (x, y) in ((16, 16), (54, 16), (16, 54), (54, 54)):
        d.rounded_rectangle([u(x), u(y), u(x + 26), u(y + 26)], radius=u(6), fill=W)
    finish(img, "layout")


def icon_chevron(name: str, down: bool):
    img, d = canvas()
    pts = [(24, 36), (48, 62), (72, 36)] if down else [(24, 62), (48, 36), (72, 62)]
    line(d, pts, 9)
    finish(img, name)


def icon_note():
    img, d = canvas()
    d.rounded_rectangle([u(20), u(10), u(76), u(86)], radius=u(8), outline=W, width=int(u(6)))
    for y in (34, 50, 66):
        line(d, [(32, y), (64, y)], 5)
    finish(img, "note")


def icon_restore():
    img, d = canvas()
    d.arc([u(16), u(16), u(80), u(80)], 40, 330, fill=W, width=int(u(8)))
    d.polygon([(u(70), u(10)), (u(84), u(36)), (u(56), u(34))], fill=W)
    finish(img, "restore")


def icon_save():
    img, d = canvas()
    d.rounded_rectangle([u(14), u(14), u(82), u(82)], radius=u(8), outline=W, width=int(u(6)))
    d.rectangle([u(28), u(14), u(62), u(38)], fill=W)
    d.rounded_rectangle([u(28), u(54), u(68), u(82)], radius=u(4), fill=W)
    finish(img, "save")


def icon_duplicate():
    icon_copy()
    os.replace(os.path.join(OUT_DIR, "copy.png"), os.path.join(OUT_DIR, "duplicate.png"))
    icon_copy()


def app_icon():
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, size, size], radius=110, fill=(108, 99, 255, 255))
    mic = Image.open(os.path.join(OUT_DIR, "mic.png")).resize((300, 300), Image.LANCZOS)
    img.alpha_composite(mic, (106, 96))
    img.save(os.path.join(OUT_DIR, "app_icon.png"))

    splash = Image.new("RGBA", (1080, 1920), (18, 18, 18, 255))
    splash.alpha_composite(img.resize((320, 320), Image.LANCZOS), (380, 800))
    splash.save(os.path.join(OUT_DIR, "presplash.png"))


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    icon_mic(); icon_record(); icon_stop(); icon_pause(); icon_play()
    icon_search(); icon_settings(); icon_plus(); icon_minus(); icon_trash()
    icon_star(True); icon_star(False); icon_pin(); icon_folder(); icon_back()
    icon_check(); icon_close(); icon_menu(); icon_mindmap(); icon_export()
    _curved_arrow("undo", False); _curved_arrow("redo", True)
    icon_copy(); icon_select_all(); icon_layout()
    icon_chevron("expand", True); icon_chevron("collapse", False)
    icon_note(); icon_restore(); icon_save()
    icon_duplicate()
    app_icon()
    print(f"Generated {len(os.listdir(OUT_DIR))} icons in {OUT_DIR}")


if __name__ == "__main__":
    main()
