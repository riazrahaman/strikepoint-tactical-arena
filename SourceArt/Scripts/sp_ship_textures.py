"""Strikepoint: paints the tiling textures of the ship, the sea and the sky. Needs numpy and Pillow.

Every texture is computed here from noise, so there is no outside art. Written to SourceArt/Textures/.
  T_Paint_M   R rust, G dirt running down, B soft patches      T_Paint_N   dents, chips
  T_Deck_M    R rust, G puddles, B worn patches                T_Deck_N    anti-slip grit
  T_Wood_M    R knots, G dark grain, B board tone              T_Wood_N    grain
  T_Water_N   ripples                                          T_Sky_M     R thick cloud, G thin cloud, B foam
"""
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Textures")


def noise(size, seed, low, high, slope=1.0, stretch=(1.0, 1.0)):
    """Seamless noise, 0 to 1 with an even spread. low and high: waves per tile. stretch x > 1 makes it narrow in x."""
    rng = np.random.default_rng(seed)
    spectrum = np.fft.rfft2(rng.standard_normal((size, size), dtype=np.float32))
    y = np.fft.fftfreq(size, 1 / size)[:, None] / stretch[1]
    x = np.fft.rfftfreq(size, 1 / size)[None] / stretch[0]
    r = np.hypot(x, y)
    keep = np.exp(-(low / np.maximum(r, 1e-6)) ** 4) * np.exp(-(r / high) ** 4)
    field = np.fft.irfft2(spectrum * keep / np.maximum(r, 1e-6) ** slope, (size, size))
    field /= field.std()
    return (1 / (1 + np.exp(-1.7 * field))).astype(np.float32)      # close to an even spread


def step(value, low, high):
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def save(name, *channels):
    data = np.stack([np.clip(c, 0, 1) * 255 for c in channels], -1).astype(np.uint8)
    Image.fromarray(data).save(os.path.join(OUT, f"{name}.png"), compress_level=9)


def save_normal(name, height, strength):
    """Unreal reads green downwards. height is in texels."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength / 2
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength / 2
    size = np.sqrt(dx * dx + dy * dy + 1)
    save(name, 0.5 - dx / size / 2, 0.5 - dy / size / 2, 0.5 + 0.5 / size)


def paint(size=2048):
    patches = noise(size, 1, 1, 24, 1.6)
    fine = noise(size, 2, 6, 500, 1.15)
    where = noise(size, 3, 1, 10, 1.0)
    # Rust sits in a few places, with chips inside them and hardly any elsewhere
    chips = fine * 0.62 + where * 0.38
    rust = step(chips, 0.55, 0.95)
    runs = noise(size, 4, 3, 260, 1.0, (9, 0.55))
    streak = step(runs, 0.52, 0.98) * (0.35 + 0.65 * step(noise(size, 5, 1, 8), 0.3, 0.8))
    save("T_Paint_M", rust, streak, patches)
    chipped = step(rust, 0.42, 0.55)
    dents = noise(size, 6, 1.5, 9, 1.4)
    save_normal("T_Paint_N", dents * 26 + noise(size, 7, 60, 380, 0.6) * 0.5 - chipped * 1.1 + chipped * fine * 1.6, 1.0)


def deck(size=2048):
    rust = step(noise(size, 11, 2, 420, 1.1) * 0.6 + noise(size, 12, 1, 9) * 0.4, 0.55, 0.95)
    puddle = step(noise(size, 13, 1, 22, 1.7), 0.60, 0.80)
    worn = noise(size, 14, 1, 160, 1.25)
    save("T_Deck_M", rust, puddle, worn)
    grit = step(noise(size, 15, 150, 420, 0.2), 0.45, 0.85)
    save_normal("T_Deck_N", grit * (1 - puddle * 0.85) * (1.5 - worn * 0.7) + noise(size, 16, 1, 8, 1.4) * 9, 1.0)


def wood(size=1024):
    grain = noise(size, 21, 3, 400, 0.9, (0.45, 14))
    tone = noise(size, 22, 1, 40, 1.2, (0.5, 5))
    knots = step(noise(size, 23, 3, 14, 0.4, (0.8, 1.6)), 0.90, 0.99)
    save("T_Wood_M", knots, grain, tone)
    save_normal("T_Wood_N", grain * 2.6 + noise(size, 24, 60, 400, 0.4) * 0.8, 1.0)


def water(size=1024):
    crests = 1 - np.abs(noise(size, 31, 2, 60, 1.35) * 2 - 1)
    save_normal("T_Water_N", crests * 9 + noise(size, 32, 2, 160, 1.5) * 20, 1.0)


def sky(size=2048):
    body = noise(size, 41, 1.2, 700, 1.55)
    puff = 1 - np.abs(noise(size, 42, 4, 260, 1.35) * 2 - 1)
    thick = np.clip(body * 0.82 + puff * 0.18, 0, 1)
    thin = noise(size, 43, 1, 500, 1.5, (0.6, 2.2))
    web = 1 - np.abs(noise(size, 44, 5, 90, 1.2) * 2 - 1)
    foam = step(web, 0.55, 0.98) * (0.4 + 0.6 * noise(size, 45, 40, 600, 0.5))
    save("T_Sky_M", thick, thin, foam)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        for job in [pool.submit(work) for work in (paint, deck, wood, water, sky)]:
            job.result()
