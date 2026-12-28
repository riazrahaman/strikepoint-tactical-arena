"""Strikepoint: paints the tiling textures of the two cities. Needs numpy, Pillow and opencv-python-headless.

Computed from noise and drawing, no outside art. Written to SourceArt/Textures/City/.
_M textures: R lines (cracks, joints, mortar), G tone from piece to piece, B dirt.   _N: normals.   _D: colour and alpha.
"""
import math
import os
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np
from PIL import Image

from sp_ship_textures import noise, step

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Textures", "City")


def save(name, *channels):
    data = np.stack([np.clip(c, 0, 1) * 255 for c in channels], -1).astype(np.uint8)
    Image.fromarray(data).save(os.path.join(OUT, f"{name}.png"), compress_level=9)


def save_normal(name, height, strength=1.0):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength / 2
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength / 2
    size = np.sqrt(dx * dx + dy * dy + 1)
    save(name, 0.5 - dx / size / 2, 0.5 - dy / size / 2, 0.5 + 0.5 / size)


def cracks(size, seed, cells, width):
    """Borders between random cells, bent by noise. 1 on the crack."""
    rng = np.random.default_rng(seed)
    points = rng.random((cells, 2)) * size
    around = np.concatenate([points + [i * size, j * size] for i in (-1, 0, 1) for j in (-1, 0, 1)])
    small = size // 2
    y, x = np.mgrid[0:small, 0:small].astype(np.float32) * 2
    bend = [(noise(size, seed + k, 2, 40, 2.2)[::2, ::2] - 0.5) * size * 0.09 for k in (1, 2)]
    x, y = x + bend[0], y + bend[1]
    first, second = np.full(x.shape, 1e9, np.float32), np.full(x.shape, 1e9, np.float32)
    for px, py in around:
        if -size * 0.4 < px < size * 1.4 and -size * 0.4 < py < size * 1.4:
            far = np.hypot(x - px, y - py)
            second = np.where(far < first, first, np.minimum(second, far))
            first = np.minimum(first, far)
    line = np.clip(1 - (second - first) / width, 0, 1)
    broken = step(noise(size, seed + 5, 1.5, 9)[::2, ::2], 0.25, 0.5)
    return cv2.resize(line * broken, (size, size), interpolation=cv2.INTER_LINEAR)


def concrete(size=1024):
    line = cracks(size, 101, 12, 3.2)
    pits = step(noise(size, 104, 60, 400, 0.3), 0.93, 0.99)
    tone = noise(size, 105, 1, 90, 1.4)
    runs = step(noise(size, 106, 3, 200, 1.0, (8, 0.5)), 0.45, 0.98)
    save("T_Concrete_M", np.maximum(line, pits * 0.6), tone, runs * 0.75 + noise(size, 107, 1, 12) * 0.25)
    save_normal("T_Concrete_N", tone * 7 + noise(size, 108, 80, 420, 0.4) * 0.9 - line * 3.0 - pits * 2.2)


def brick(size=1024):
    """2 m of brick wall: 8 long, 26 courses."""
    across, courses = 8, 26
    w, h = size / across, size / courses
    rng = np.random.default_rng(111)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    x += (noise(size, 112, 20, 200, 0.8) - 0.5) * 3.5
    y += (noise(size, 113, 20, 200, 0.8) - 0.5) * 3.5
    row = np.floor(y / h).astype(int) % courses
    shift = x + (row % 2) * w / 2
    column = np.floor(shift / w).astype(int) % across
    edge = np.minimum(np.minimum(shift % w, w - shift % w), np.minimum(y % h, h - y % h))
    mortar = 1 - step(edge, 2.0, 4.0)
    tone = rng.random((courses, across)).astype(np.float32)[row, column]
    tone = np.clip(tone * 0.72 + noise(size, 114, 8, 300, 1.0) * 0.28, 0, 1)
    dirt = noise(size, 115, 1, 30, 1.2) * 0.6 + step(noise(size, 116, 3, 200, 1.0, (6, 0.6)), 0.5, 1) * 0.4
    save("T_Brick_M", mortar, tone, dirt)
    save_normal("T_Brick_N", (1 - mortar) * 3.2 + noise(size, 117, 30, 400, 0.7) * 2.2 + tone * 1.0)


def asphalt(size=1024):
    line = np.maximum(cracks(size, 121, 16, 3.6), cracks(size, 131, 60, 2.4) * step(noise(size, 141, 1, 6), 0.62, 0.8))
    stones = noise(size, 122, 180, 700, 0.1)
    patch = noise(size, 123, 1, 20, 1.5)
    save("T_Asphalt_M", line, np.clip(0.5 + (stones - 0.5) * 0.9 + (patch - 0.5) * 0.4, 0, 1), noise(size, 124, 1, 60, 1.3))
    save_normal("T_Asphalt_N", stones * 1.5 + patch * 3 - line * 3.5)


def paving(size=1024):
    """2.4 m of paving: 4 x 4 slabs, every other row shifted."""
    count = 4
    w = size / count
    rng = np.random.default_rng(151)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    row = np.floor(y / w).astype(int) % count
    shift = x + (row % 2) * w / 2
    column = np.floor(shift / w).astype(int) % count
    edge = np.minimum(np.minimum(shift % w, w - shift % w), np.minimum(y % w, w - y % w))
    joint = 1 - step(edge, 3.5, 7)
    tone = rng.random((count, count)).astype(np.float32)[row, column]
    fine = noise(size, 152, 60, 600, 0.4)
    line = np.maximum(joint, cracks(size, 153, 8, 2.4) * 0.8)
    save("T_Paving_M", line, np.clip(tone * 0.6 + fine * 0.4, 0, 1), noise(size, 154, 1, 50, 1.3))
    save_normal("T_Paving_N", (1 - joint) * 3.2 + fine * 1.1 + tone * 2)


def soil(size=1024):
    """Grass and earth from above. G: grass, R: stones, B: tone."""
    blades = np.maximum.reduce([noise(size, 161 + k, 40, 500, 0.35, s) for k, s in enumerate(((3, 0.7), (0.7, 3), (2, 2)))])
    where = noise(size, 165, 1, 40, 1.2)
    stones = step(noise(size, 166, 60, 160, 0.2), 0.94, 0.985)
    save("T_Soil_M", stones, np.clip(step(where, 0.2, 0.62) * (0.45 + 0.6 * blades), 0, 1), np.clip(blades * 0.6 + where * 0.4, 0, 1))
    save_normal("T_Soil_N", blades * 6 + stones * 5 + where * 6)


# ------------------------------------------------------------------ plants
def leaf(picture, alpha, x, y, angle, length, wide, color):
    """One pointed leaf with a lighter middle."""
    c, s = math.cos(angle), math.sin(angle)
    t = np.linspace(0, 1, 9)
    half = wide * np.sin(np.pi * t ** 0.75) * 0.5
    spine = np.stack([x + c * t * length, y + s * t * length], 1)
    side = np.stack([-s * half, c * half], 1)
    outline = np.concatenate([spine + side, (spine - side)[::-1]])
    fixed = np.round(outline * 16).astype(np.int32)
    cv2.fillPoly(picture, [fixed], color, cv2.LINE_AA, 4)
    cv2.fillPoly(alpha, [fixed], 255, cv2.LINE_AA, 4)
    dark = tuple(v * 0.78 for v in color)
    cv2.fillPoly(picture, [np.round(np.concatenate([spine, (spine - side)[::-1]]) * 16).astype(np.int32)], dark, cv2.LINE_AA, 4)


def spread(picture, alpha):
    """Carries the leaf colour outwards, so small mips have no dark rim."""
    filled = picture.copy()
    weight = (alpha > 0).astype(np.float32)
    for radius in (3, 9, 27, 81):
        near = cv2.GaussianBlur(filled * weight[..., None], (0, 0), radius)
        amount = cv2.GaussianBlur(weight, (0, 0), radius)
        new = near / np.maximum(amount, 1e-4)[..., None]
        filled = np.where((weight > 0)[..., None], filled, new)
        weight = np.maximum(weight, (amount > 0.02).astype(np.float32))
    return filled


def plants(size=2048):
    """Four pictures in one: branch with leaves, second branch, grass, ivy."""
    rng = np.random.default_rng(171)
    picture, alpha = np.zeros((size, size, 3), np.float32), np.zeros((size, size), np.uint8)
    half = size // 2

    def green(light=1.0):
        base_color = np.array([rng.uniform(50, 88), rng.uniform(82, 122), rng.uniform(24, 46)]) * light * rng.uniform(0.75, 1.15)
        return tuple(float(v) for v in base_color)

    def branch(cx, cy, reach, count, length):
        twigs = []
        for k in range(11):
            a = math.tau * k / 11 + rng.uniform(-0.2, 0.2)
            end = reach * rng.uniform(0.65, 0.95)
            p = np.array([[cx + math.cos(a) * end * t + rng.uniform(-9, 9), cy + math.sin(a) * end * t + rng.uniform(-9, 9)] for t in np.linspace(0, 1, 6)])
            twigs.append(p)
            for i in range(5):
                cv2.line(picture, tuple(int(v) for v in p[i]), tuple(int(v) for v in p[i + 1]), (62, 48, 34), 7 - i, cv2.LINE_AA)
                cv2.line(alpha, tuple(int(v) for v in p[i]), tuple(int(v) for v in p[i + 1]), 255, 7 - i, cv2.LINE_AA)
        for layer in range(count):
            p = twigs[rng.integers(len(twigs))]
            t = rng.uniform(0.15, 1) * 4.99
            i = int(t)
            spot = p[i] + (p[i + 1] - p[i]) * (t - i)
            way = math.atan2(*(p[i + 1] - p[i])[::-1]) + rng.uniform(-1.3, 1.3)
            leaf(picture, alpha, spot[0], spot[1], way, length * rng.uniform(0.7, 1.2), length * rng.uniform(0.38, 0.55), green(0.65 + 0.45 * layer / count))

    branch(half * 0.5, half * 0.5, half * 0.40, 420, 74)
    branch(half * 1.5, half * 0.5, half * 0.41, 300, 88)
    for _ in range(330):                                # grass, growing up from the lower rim
        x = half * 0.5 + rng.normal(0, half * 0.17)
        length = half * rng.uniform(0.25, 0.86)
        lean = (x - half * 0.5) / half * 1.1 + rng.normal(0, 0.16)
        t = np.linspace(0, 1, 10)
        path = np.stack([x + np.sin(lean) * length * t ** 1.5, size - 6 - length * t * np.cos(lean * 0.8)], 1)
        wide = rng.uniform(5, 11) * (1 - t ** 1.6)
        outline = np.concatenate([path + np.stack([wide, 0 * wide], 1), (path - np.stack([wide, 0 * wide], 1))[::-1]])
        outline[:, 0] = np.clip(outline[:, 0], 6, half - 6)
        color = np.array([rng.uniform(86, 142), rng.uniform(104, 138), rng.uniform(44, 66)]) * rng.uniform(0.6, 1.05)
        fixed = np.round(outline * 16).astype(np.int32)
        cv2.fillPoly(picture, [fixed], tuple(float(v) for v in color), cv2.LINE_AA, 4)
        cv2.fillPoly(alpha, [fixed], 255, cv2.LINE_AA, 4)
    order = np.sort(rng.random(620))
    for k in order:                                     # ivy, hanging from the upper rim
        x = half + 60 + rng.random() * (half - 120)
        low = half * (0.45 + 0.5 * math.sin(x * 0.011) ** 2)
        y = half + 20 + k * low * rng.uniform(0.5, 1)
        way = math.pi / 2 + rng.uniform(-1.0, 1.0)
        for turn in (-0.55, 0, 0.55):
            leaf(picture, alpha, x, y, way + turn, 62 * rng.uniform(0.7, 1.1), 36, green(0.9))
    picture = spread(picture, alpha)
    Image.fromarray(np.dstack([np.clip(picture, 0, 255), alpha]).astype(np.uint8)).save(os.path.join(OUT, "T_Plants_D.png"), compress_level=9)


def bark(size=512):
    ridges = noise(size, 181, 3, 90, 0.9, (3.0, 0.5))
    save("T_Bark_M", 1 - step(ridges, 0.05, 0.4), ridges, noise(size, 182, 1, 20))
    save_normal("T_Bark_N", ridges * 9)


def main():
    os.makedirs(OUT, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        for job in [pool.submit(f) for f in (concrete, brick, asphalt, paving, soil, plants, bark)]:
            job.result()


if __name__ == "__main__":
    main()
