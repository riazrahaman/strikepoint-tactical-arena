"""Strikepoint: paints the uniforms, skins and gear cloth of the six operators.

  python sp_operator_textures.py        needs numpy, Pillow, opencv-python-headless and the assets named in sp_human.py
Seams and skin come from MakeHuman's photo textures (CC0), the folds from sp_cloth.py. Camouflage is computed here.
Written to SourceArt/Textures/Operators/.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sp_human as human  # noqa: E402
from sp_operator_list import OPERATORS  # noqa: E402
from sp_ship_textures import noise, step  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Textures", "Operators")

# sRGB. First the ground, then each layer painted over it: colour, share covered, waves per tile, stretch
CAMO = {
    "Multicam": ((158, 140, 110), [((126, 119, 86), 0.42, 7, (0.55, 1)), ((104, 86, 62), 0.24, 9, (0.5, 1.1)), ((86, 92, 62), 0.19, 9, (0.5, 1)),
                                  ((190, 176, 146), 0.10, 15, (0.4, 1.6)), ((56, 44, 34), 0.10, 14, (0.35, 1.6))]),
    "Desert": ((186, 164, 128), [((160, 132, 98), 0.40, 6, (0.5, 1)), ((206, 190, 158), 0.22, 8, (0.45, 1.2)), ((124, 96, 68), 0.13, 10, (0.4, 1.4))]),
    "Woodland": ((104, 104, 66), [((58, 70, 42), 0.45, 6, (0.7, 1)), ((84, 62, 42), 0.32, 7, (0.7, 1)), ((28, 29, 25), 0.17, 8, (0.55, 1.2))]),
    "Urban": ((122, 126, 130), [((82, 86, 92), 0.42, 7, (0.6, 1)), ((158, 161, 163), 0.18, 9, (0.5, 1.1)), ((38, 40, 44), 0.18, 9, (0.5, 1.3))]),
    "Arctic": ((214, 217, 218), [((172, 178, 182), 0.34, 6, (0.55, 1)), ((120, 128, 134), 0.12, 9, (0.4, 1.4))]),
    "Olive": ((86, 87, 58), []), "OliveDark": ((62, 65, 43), []), "Coyote": ((136, 107, 74), []), "Tan": ((160, 137, 102), []),
    "Grey": ((112, 116, 118), []), "Navy": ((42, 47, 56), []), "Black": ((36, 37, 39), []),
}


def camo(name, part):
    """A square of cloth colour, 0 to 1."""
    ground, layers = CAMO[name]
    picture = np.ones((part, part, 3), np.float32) * np.array(ground, np.float32)
    for index, (color, share, waves, stretch) in enumerate(layers):
        field = noise(part, 700 + index * 13, waves * 0.28, waves * 3, 1.5, stretch)
        cut = np.quantile(field, 1 - share)
        cover = step(field, cut - 0.012, cut + 0.012)[..., None]
        picture = picture * (1 - cover) + np.array(color, np.float32) * cover
    fade = noise(part, 790, 1, 30, 1.4)[..., None]
    return picture * (0.93 + 0.14 * fade) / 255


def weave(size, threads):
    """Cordura: crossing threads. Returns brightness around 1 and height."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) * (threads * np.pi / size)
    over = np.sign(np.sin(x) * np.sin(y))
    height = np.where(over > 0, np.abs(np.sin(x)), np.abs(np.sin(y)))
    return 0.86 + 0.20 * height, height


def load(path, size=None):
    picture = Image.open(path).convert("RGB")
    if size:
        picture = picture.resize((size, size), Image.LANCZOS)
    return np.asarray(picture, np.float32) / 255


def save(name, picture):
    Image.fromarray((np.clip(picture, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, f"{name}.png"), compress_level=9)


def relief(photo, wide):
    """The folds in a cloth photo without its colour: around 1."""
    light = photo.mean(2)
    return light / np.maximum(cv2.GaussianBlur(light, (0, 0), wide), 0.02)


def uniform():
    """What every uniform shares. R: folds and seams, half bright is flat. G: trousers."""
    folder = os.path.join(human.ASSETS, "clothes", "male_casualsuit01")
    photo = load(os.path.join(folder, "male_casualsuit01_diffuse.png"))
    size = photo.shape[0]
    folds = relief(photo, 14)                           # seams and pockets. The large folds come from sp_cloth.py
    legs = np.zeros((size, size), np.float32)
    legs[:, int(size * 0.355):int(size * 0.715)] = 1
    folds = np.where(legs > 0, np.clip(folds, 0.35, 1.6) ** 0.7, np.clip(folds, 0.5, 1.5) ** 1.1)
    save("T_Uniform_M", np.stack([folds / 2, legs, np.zeros_like(legs)], -1))


def region(person, inside):
    """Paints a value per body point into the skin's layout."""
    size = 2048
    picture = np.zeros((size, size), np.float32)
    for corners, spots, group in person.faces:
        if group != "body" or inside[corners].max() <= 0:
            continue
        flat = person.uvs[spots] * [size, -size] + [0, size]
        cv2.fillConvexPoly(picture, np.round(flat).astype(np.int32), float(inside[corners].mean()))
    return cv2.GaussianBlur(picture, (0, 0), 6)


def weathered(picture, race):
    """The photos are pale studio skin. Soldiers have been outside: a tan, uneven redness, and pores."""
    tan = {"caucasian": (0.95, 0.85, 0.76), "asian": (0.95, 0.86, 0.76), "african": (1.0, 0.97, 0.94)}[race]
    light = picture.mean(2, keepdims=True)
    picture = light + (picture - light) * 0.98
    picture = np.clip(picture, 0, 1) ** 1.10 * np.array(tan, np.float32)
    red = noise(2048, 41, 6, 60, 1.2)[..., None]
    spots = noise(2048, 43, 150, 700, 0.4)[..., None]
    return picture * (1 + (red - 0.5) * np.array([0.05, -0.05, -0.06], np.float32)) * (0.96 + 0.08 * spots)


def skin(name, look):
    source = next(f for f in os.listdir(os.path.join(human.ASSETS, "skins", look["skin"])) if f.endswith(".png"))
    picture = load(os.path.join(human.ASSETS, "skins", look["skin"], source), 2048)
    person = human.build(look["gender"], look["race"])
    points = person.scene()
    picture = weathered(picture, look["race"])
    head = person.weights[:, person.bones.index("head")] + person.weights[:, person.bones.index("neck_01")] * 0.5
    eyes = points[sorted(person.groups["helper-l-eye"])].mean(0)
    x, y, z = (points - eyes * [0, 1, 1]).T
    hair = noise(2048, 61, 60, 900, 0.5, (1.0, 0.5))
    # Short hair: above the forehead, down in front of the ears and to the neck behind them
    line = np.interp(y, [0.02, 0.045, 0.07, 0.085, 0.10, 0.12, 0.16], [0.062, 0.055, 0.020, 0.010, 0.012, -0.035, -0.055])
    if look.get("braid"):                               # combed back over and behind the ears
        line = np.interp(y, [0.02, 0.042, 0.054, 0.070, 0.082, 0.098, 0.108, 0.16], [0.062, 0.045, 0.012, -0.012, 0.004, -0.012, -0.045, -0.075])
    scalp = region(person, np.clip((z - line) / 0.012, 0, 1) * (head > 0.3) * (np.abs(x) < 0.083))
    amount = np.clip(scalp * (0.62 + 0.45 * hair), 0, 0.93)
    if look.get("beard"):
        mouth = np.exp(-((x / 0.022) ** 2 + ((z + 0.071) / 0.0085) ** 2))
        low = np.clip((-0.030 - np.abs(x) * 0.10 - z + np.clip(np.abs(x) - 0.045, 0, 1) * 1.6) / 0.018, 0, 1)
        front = np.clip((0.085 - y) / 0.02, 0, 1) * np.clip((z + 0.134) / 0.012, 0, 1)
        cheek = 1 - np.exp(-(((np.abs(x) - 0.030) / 0.013) ** 2 + ((z + 0.044) / 0.014) ** 2)) * 0.9
        mask = region(person, low * front * cheek * (1 - np.clip(mouth * 1.6, 0, 1)) * (head > 0.3))
        amount = np.maximum(amount, np.clip(mask * look["beard"] * (0.60 + 0.38 * hair), 0, 0.90))
    amount = amount[..., None]
    # Under a braid the scalp has the colour the strands get in the material
    shade = [min(c ** 1.5 * 1.6, 1) ** 0.4545 * 0.85 for c in look["hair_color"]] if look.get("braid") else look["hair_color"]
    picture = picture * (1 - amount) + np.array(shade) * (0.75 + 0.6 * hair[..., None]) * amount
    save(f"T_{name}_Skin_D", picture)


def cloth(name):
    """A square of 60 cm, for uniforms and gear."""
    thread, _ = weave(1024, 256)
    wear = noise(1024, 88, 2, 200, 1.2)[..., None]
    save(f"T_Cloth_{name}_D", camo(name, 1024) * thread[..., None] * (0.9 + 0.2 * wear))


def gear():
    """Vests and pouches: rows of sewn-on webbing, 25 mm every 37.5 mm, stitched down every 37.5 mm. 60 cm to a tile."""
    y, x = np.mgrid[0:1024, 0:1024].astype(np.float32) * (16 / 1024)
    down, along = np.abs(y % 1 - 0.5), np.abs(x % 1 - 0.5)
    band = 1 - step(down, 0.315, 0.345)
    ribs = 0.12 * np.sin(y * 2 * np.pi * 8) * band
    stitch = band * (1 - step(along, 0.02, 0.06)) * (0.75 + 0.25 * np.sign(np.sin(y * 2 * np.pi * 6)))
    _, thread = weave(1024, 256)
    height = band * 2.4 + ribs - stitch * 1.9 + (1 - band) * thread * 0.5 + noise(1024, 91, 2, 40, 1.3) * 5
    save("T_Gear_N", slopes(cv2.GaussianBlur(height, (0, 0), 0.8)))


def slopes(height):
    """A normal map with green pointing down. The height wraps around."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / 2
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / 2
    size = np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([0.5 - dx / size / 2, 0.5 - dy / size / 2, 0.5 + 0.5 / size], -1)


def normals():
    _, height = weave(1024, 256)
    save("T_Cloth_N", slopes(height * 0.8 + noise(1024, 89, 2, 60, 1.3) * 3))
    boots = load(os.path.join(human.ASSETS, "clothes", "shoes03", "shoes03_diffuse.png"))
    light = np.clip(boots.mean(2) * 2.2 + 0.30, 0, 1.2)[..., None]
    save("T_Boots_D", np.repeat(light * (0.75 + 0.25 * noise(1024, 90, 3, 300, 1.0)[..., None]), 3, 2))


def hair():
    """Brightness of the strands, and alpha where there are any."""
    for name, *place in (("T_Hair", "hair", "braid01", "braid01_diffuse.png"), ("T_BrowsM", "eyebrows", "eyebrow010", "eyebrow010.png"),
                         ("T_BrowsF", "eyebrows", "eyebrow001", "eyebrow001.png"), ("T_Lashes", "eyelashes", "eyelashes01", "eyelashes01.png")):
        picture = np.asarray(Image.open(os.path.join(human.ASSETS, *place)).convert("RGBA"), np.float32) / 255
        light = picture[..., :3].mean(2)
        light = light / np.median(light[picture[..., 3] > 0.5])  / 2 if name == "T_Hair" else np.full_like(light, 0.5)
        if name == "T_Hair":                            # softer, so that fair hair has no dark blotches
            light = 0.5 + (light - 0.5) * 0.55
        save(f"{name}_D", np.dstack([light, light, light, picture[..., 3]]))
    for color in sorted({look["eyes"] for look in OPERATORS.values()}):
        picture = Image.open(os.path.join(human.ASSETS, "eyes", "materials", f"{color}_eye.png")).convert("RGBA").resize((512, 512))
        save(f"T_Eyes_{color.title()}_D", np.asarray(picture, np.float32) / 255)


def main():
    os.makedirs(OUT, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        jobs = [pool.submit(hair), pool.submit(normals), pool.submit(gear), pool.submit(uniform)] + [pool.submit(cloth, name) for name in CAMO]
        jobs += [pool.submit(skin, name, look) for name, look in OPERATORS.items()]
        for job in jobs:
            job.result()


if __name__ == "__main__":
    main()
