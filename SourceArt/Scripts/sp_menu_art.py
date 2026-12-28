"""Strikepoint: makes the home screen pictures from the menu sheet (1280 x 720).

  python sp_menu_art.py <home sheet> <map 01 sheet> <map 02 sheet>
Needs numpy, pillow and opencv-python-headless. Writes T_*.png into SourceArt/UI.
The sheet's own buttons and text are painted out, because the game draws them live in the same places.
"""
import os
import sys

import cv2
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "UI")
SCALE = 2


def save(name, picture):
    cv2.imwrite(os.path.join(OUT, name + ".png"), picture)


def enlarge(picture, scale=SCALE):
    """Lanczos plus a light unsharp mask."""
    big = cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_LANCZOS4)
    return cv2.addWeighted(big, 1.35, cv2.GaussianBlur(big, (0, 0), 1.6), -0.35, 0)


def paint_out(picture, boxes, radius=5):
    mask = np.zeros(picture.shape[:2], np.uint8)
    for x, y, w, h in boxes:
        mask[y:y + h, x:x + w] = 255
    return cv2.inpaint(picture, mask, radius, cv2.INPAINT_TELEA)


def backdrop(sheet):
    """Sky, sea, ship and operator without any interface."""
    # Small things over sky and sea
    clean = paint_out(sheet, [(642, 40, 206, 32), (878, 30, 374, 52), (1050, 682, 204, 24)])
    # Everything under the panels: only a dark mood is needed there, so stretch the clean strip beside them
    strip = clean[:, 645:662].mean(axis=1).astype(np.float32)
    strip = cv2.GaussianBlur(strip[:, None, :], (1, 0x3f), 14)[:, 0]
    across = np.linspace(0, 1, 662)[None, :, None] ** 3.2
    dark = np.array([30, 22, 14], np.float32)
    left = dark * (1 - across) + strip[:, None, :] * across
    rng = np.random.default_rng(3)
    left += cv2.GaussianBlur(rng.normal(0, 26, (720, 662)).astype(np.float32), (0, 0), 9)[..., None]
    blend = np.ones((1, 662, 1), np.float32)
    blend[0, 642:, 0] = np.linspace(1, 0, 20)
    clean = clean.astype(np.float32)
    clean[:, :662] = left * blend + clean[:, :662] * (1 - blend)
    return np.clip(clean, 0, 255).astype(np.uint8)


def glow_button(width, height, stops, margin, chevrons):
    """A lit button at double size: gradient, bright rim, soft light around it. BGRA."""
    s, m = SCALE, margin * SCALE
    w, h = width * s, height * s
    x = np.linspace(0, 1, w)
    colors = np.stack([np.interp(x, [p for p, _ in stops], [c[i] for _, c in stops]) for i in range(3)], -1)
    face = np.repeat(colors[None], h, 0)
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / s
    centre = np.exp(-(((xx / w - 0.5) / 0.42) ** 2 + ((yy / h - 0.5) / 0.7) ** 2))[..., None]
    face = face * (0.80 + 0.32 * centre)
    face += (np.exp(-edge / 5)[..., None] * 0.35 + (edge < 1.3)[..., None] * 0.8) * (255 - face) * 0.75
    if chevrons:
        for side in (0, 1):
            for i, strength in enumerate((0.16, 0.42)):
                cx = (15 + i * 13) * s if side == 0 else w - (15 + i * 13) * s
                way = 1 if side == 0 else -1
                points = np.array([[cx, h * 0.28], [cx + way * 16 * s, h * 0.5], [cx, h * 0.72]], np.int32)
                layer = np.zeros((h, w), np.uint8)
                cv2.polylines(layer, [points], False, 255, 5 * s, cv2.LINE_AA)
                face += (layer[..., None] / 255.0) * strength * (255 - face)
    out = np.zeros((h + 2 * m, w + 2 * m, 4), np.float32)
    solid = np.zeros(out.shape[:2], np.float32)
    solid[m:-m, m:-m] = 1
    full = np.repeat(np.pad(colors, ((m, m), (0, 0)), mode="edge")[None], h + 2 * m, 0)
    glow = cv2.GaussianBlur(solid, (0, 0), margin * s / 2.6)
    out[..., :3] = full
    out[..., 3] = glow * 255 * 0.75
    out[m:-m, m:-m, :3] = face
    out[m:-m, m:-m, 3] = 255
    return np.clip(out, 0, 255).astype(np.uint8)


def city(sheet_file):
    """The first view on a map sheet, cut to the shape of the map picture."""
    sheet = cv2.imread(sheet_file)
    height, width = sheet.shape[:2]
    view = sheet[int(height * 0.40):int(height * 0.40) + 146, 24:24 + 276]
    return enlarge(view)


def main():
    home, abandoned, normal = sys.argv[1:4]
    sheet = cv2.imread(home)
    if sheet is None or sheet.shape[:2] != (720, 1280):
        raise SystemExit("The home sheet must be 1280 x 720")
    save("T_Home_Backdrop", enlarge(backdrop(sheet)))
    save("T_Home_Avatar", enlarge(sheet[38:74, 886:922], 3))
    ship = sheet[256:397, 353:622]
    save("T_Map_CargoShip", enlarge(paint_out(ship, [(5, 3, 95, 24), (5, 119, 158, 19)])))
    news = sheet[550:635, 34:314]
    save("T_Home_News", enlarge(paint_out(news, [(0, 0, 54, 24), (8, 31, 236, 48)], 4)))
    save("T_Map_AbandonedCity", city(abandoned))
    save("T_Map_NormalCity", city(normal))
    amber, light, teal = (70, 160, 238), (150, 215, 250), (190, 190, 110)     # BGR
    save("T_Button_Play", glow_button(283, 92, [(0, amber), (0.42, light), (0.66, (170, 205, 205)), (1, teal)], 14, True))
    save("T_Button_Start", glow_button(271, 66, [(0, (60, 150, 212)), (0.5, (125, 205, 250)), (1, (60, 150, 212))], 12, False))


main()
