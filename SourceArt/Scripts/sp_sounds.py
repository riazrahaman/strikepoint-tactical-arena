"""Strikepoint: synthesises the first sound set into SourceArt/Audio as 48 kHz 16-bit WAV.

Everything is made from noise and sine waves here, so there is no licence to track.
Needs numpy:  python SourceArt/Scripts/sp_sounds.py
"""
import os
import wave

import numpy as np

RATE = 48000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Audio")
rng = np.random.default_rng(7)


def seconds(length):
    return np.arange(int(length * RATE)) / RATE


def band(signal, low, high):
    """Keeps low..high Hz with soft edges."""
    spectrum = np.fft.rfft(signal)
    hz = np.fft.rfftfreq(len(signal), 1 / RATE)
    gain = 1 / (1 + (hz / high) ** 4)
    if low:
        gain *= 1 - 1 / (1 + (hz / low) ** 4)
    return np.fft.irfft(spectrum * gain, len(signal))


def noise(length, low, high):
    result = band(rng.standard_normal(int(length * RATE)), low, high)
    return result / np.abs(result).max()


def decay(length, half_life, attack=0.0005):
    t = seconds(length)
    return np.minimum(t / attack, 1) * 0.5 ** (t / half_life)


def sweep(length, start, end, half_life):
    """A sine that falls in pitch: the body of a thump."""
    t = seconds(length)
    pitch = end + (start - end) * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * decay(length, half_life)


def place(canvas, sound, at, gain=1.0):
    start = int(at * RATE)
    part = sound[: len(canvas) - start]
    canvas[start:start + len(part)] += part * gain
    return canvas


def click(pitch, length=0.05, half_life=0.006):
    """Metal on metal: a short burst with three ringing tones that don't line up."""
    t = seconds(length)
    ring = sum(np.sin(2 * np.pi * pitch * ratio * t) / (i + 1) for i, ratio in enumerate((1, 1.52, 2.37)))
    return (noise(length, 1500, 9000) * 0.7 + ring * 0.4) * decay(length, half_life)


def shot(length, crack, body, low, tail, drive):
    sound = np.zeros(int(length * RATE))
    place(sound, noise(length, 1200, 11000) * decay(length, crack), 0, 1.0)
    place(sound, noise(length, 120, 2200) * decay(length, body), 0, 1.1)
    place(sound, sweep(length, low * 3, low, body * 1.6), 0, 1.2)
    place(sound, noise(length, 90, 900) * decay(length, tail, 0.02), 0.012, 0.32)
    for delay, gain in ((0.09, 0.16), (0.17, 0.11), (0.31, 0.07)):     # steel containers answer
        place(sound, noise(length, 300, 2600) * decay(length, body * 1.5), delay, gain)
    return np.tanh(sound * drive)


def shotgun():
    sound = shot(1.3, 0.014, 0.055, 44, 0.20, 2.8)
    sound = place(sound, click(1500), 0.10, 0.12)
    return place(sound, click(1900), 0.17, 0.10)


def quiet(length, pitch, body):
    """Through a suppressor: no crack, a cough of gas and the action moving."""
    sound = np.zeros(int(length * RATE))
    place(sound, noise(length, 250, 3200) * decay(length, 0.016, 0.001), 0, 1.0)
    place(sound, sweep(length, pitch * 2.6, pitch, body), 0, 0.9)
    place(sound, noise(length, 100, 700) * decay(length, body * 2.2, 0.01), 0.008, 0.22)
    place(sound, click(2500), 0.030, 0.30)
    return place(np.tanh(sound * 1.7), click(1900), 0.055, 0.20)


def machine_gun():
    sound = shot(0.8, 0.010, 0.034, 56, 0.12, 2.5)
    return place(sound, click(1300), 0.040, 0.20)


def sniper():
    sound = shot(2.2, 0.018, 0.075, 36, 0.42, 3.2)
    for at, pitch, gain in ((0.62, 1500, 0.10), (0.78, 1050, 0.10), (0.96, 1200, 0.12), (1.06, 2000, 0.10)):    # the bolt
        place(sound, click(pitch, 0.09, 0.010), at, gain)
    return sound


def reload():
    sound = np.zeros(int(1.0 * RATE))
    for at, pitch, gain in ((0.02, 1700, 0.6), (0.10, 900, 0.35), (0.62, 1100, 0.8), (0.67, 2100, 0.5)):
        place(sound, click(pitch, 0.09, 0.010), at, gain)
    slide = noise(0.16, 900, 5000) * np.sin(np.pi * seconds(0.16) / 0.16) ** 2
    return place(sound, slide, 0.44, 0.22)


def footstep():
    """Boot on a steel deck."""
    sound = sweep(0.28, 210, 85, 0.022) * 0.9
    place(sound, noise(0.28, 200, 3000) * decay(0.28, 0.016, 0.002), 0, 0.5)
    ring = sum(np.sin(2 * np.pi * f * seconds(0.28)) for f in (311, 487, 742)) / 3
    return sound + ring * decay(0.28, 0.035) * 0.14


def footstep_stone():
    """Boot on concrete with grit under it."""
    sound = sweep(0.22, 150, 70, 0.016) * 0.8
    place(sound, noise(0.22, 300, 4200) * decay(0.22, 0.012, 0.002), 0, 0.7)
    grit = noise(0.12, 2500, 9000) * np.abs(noise(0.12, 20, 160)) * np.sin(np.pi * seconds(0.12) / 0.12)
    return place(sound, grit, 0.035, 0.35)


def splash():
    length = 1.9
    sound = sweep(length, 150, 38, 0.10) * 0.9
    place(sound, noise(length, 250, 6500) * decay(length, 0.17, 0.02), 0.01, 0.9)
    place(sound, noise(length, 500, 4000) * decay(length, 0.35, 0.15), 0.12, 0.35)
    for _ in range(26):                                     # bubbles rise in pitch
        size = rng.uniform(0.03, 0.09)
        t = seconds(size)
        first = rng.uniform(280, 900)
        bubble = np.sin(2 * np.pi * (first * t + first * 3 * t ** 2)) * np.sin(np.pi * t / size) ** 2
        place(sound, bubble, rng.uniform(0.25, 1.6), rng.uniform(0.04, 0.13))
    return np.tanh(sound * 1.3)


def tone(pitches, length, half_life, gap=0.0):
    sound = np.zeros(int(length * RATE))
    for index, pitch in enumerate(pitches):
        t = seconds(length)
        note = (np.sin(2 * np.pi * pitch * t) + 0.3 * np.sin(4 * np.pi * pitch * t)) * decay(length, half_life, 0.002)
        place(sound, note, index * gap, 0.6)
    return sound


def sea():
    """Twelve seconds that loop: the noise is made on a circle, so the ends meet."""
    length = 12.0
    t = seconds(length)
    swell = 0.55 + 0.25 * np.sin(2 * np.pi * t * 2 / length) + 0.2 * np.sin(2 * np.pi * t * 5 / length + 1.3)
    hull = noise(length, 25, 110) * 0.5
    return noise(length, 80, 1300) * swell * 0.6 + noise(length, 900, 5000) * swell ** 3 * 0.14 + hull


def wind():
    """Wind through empty windows, twelve seconds that loop."""
    length = 12.0
    t = seconds(length)
    gust = 0.5 + 0.3 * np.sin(2 * np.pi * t / length) + 0.2 * np.sin(2 * np.pi * t * 3 / length + 2.0)
    howl = noise(length, 330, 460) * gust ** 3 * 0.22 + noise(length, 560, 700) * (1 - gust) ** 2 * 0.10
    return noise(length, 60, 500) * gust * 0.8 + noise(length, 1500, 5000) * gust ** 2 * 0.10 + howl


def city():
    """Traffic a few streets away, twelve seconds that loop."""
    length = 12.0
    t = seconds(length)
    passing = 0.6 + 0.25 * np.sin(2 * np.pi * t * 2 / length) + 0.15 * np.sin(2 * np.pi * t * 3 / length + 1.0)
    hum = sum(np.sin(2 * np.pi * round(f * length) / length * t) for f in (50, 100, 150)) / 3
    return noise(length, 40, 260) * 0.8 + noise(length, 400, 1800) * passing ** 2 * 0.25 + hum * 0.05


SOUNDS = {                              # name: (sound, peak)
    "S_Fire_M4A1": (lambda: quiet(0.55, 78, 0.030), 0.80),
    "S_Fire_DMR762": (lambda: quiet(0.75, 62, 0.045), 0.88),
    "S_Fire_MP9C": (lambda: quiet(0.40, 105, 0.020), 0.70),
    "S_Fire_LMG249": (machine_gun, 0.95),
    "S_Fire_Sniper338": (sniper, 0.98),
    "S_Fire_Shotgun": (shotgun, 0.98),
    "S_Empty": (lambda: click(2300, 0.08, 0.008), 0.4),
    "S_Reload": (reload, 0.6),
    "S_Footstep_Steel": (footstep, 0.55),
    "S_Footstep_Stone": (footstep_stone, 0.55),
    "S_Splash": (splash, 0.9),
    "S_Hit": (lambda: tone((1650,), 0.10, 0.018), 0.45),
    "S_Kill": (lambda: tone((880, 1320), 0.40, 0.06, 0.07), 0.5),
    "S_Click": (lambda: tone((1100,), 0.06, 0.010), 0.3),
    "S_Sea_Loop": (sea, 0.5),
    "S_Wind_Loop": (wind, 0.42),
    "S_City_Loop": (city, 0.42),
}


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, (make, peak) in SOUNDS.items():
        sound = make()
        sound = sound * peak / np.abs(sound).max()
        if "Loop" not in name:          # no click at the end
            fade = int(0.01 * RATE)
            sound[-fade:] *= np.linspace(1, 0, fade)
        with wave.open(os.path.join(OUT, f"{name}.wav"), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(RATE)
            handle.writeframes((sound * 32767).astype("<i2").tobytes())
        print(f"{name}: {len(sound) / RATE:.2f} s")


if __name__ == "__main__":
    main()
