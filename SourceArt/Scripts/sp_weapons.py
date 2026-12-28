"""Strikepoint: builds the six weapons from scratch and saves Weapons.blend.

  python SourceArt/Scripts/sp_weapons.py                                              needs `pip install bpy`
  python SourceArt/Scripts/sp_blender.py SourceArt/Weapons/Weapons.blend sp_export.py
Weapons 05 and 06 are traced from their sheets. 01 to 04 follow the written brief.
"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sp_weapon_kit import (Part, bipod, dot_sight, grip, guard, new_collection, rail_box, ring, scope, socket,  # noqa: E402
                           suppressor, torch, trigger, upright)

BLEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Weapons", "Weapons.blend")


# ---------------------------------------------------------------- M4A1
def m4a1():
    out = new_collection("SK_W01_M4A1")
    metal, polymer, rubber = "MI_GunMetal", "MI_GunPolymer", "MI_GunRubber"
    bore = 0.056

    body = Part("W01_Body")
    # Lower receiver with the magazine well in one outline, then the upper
    body.outline([(-0.030, 0.034), (-0.030, 0.020), (-0.012, 0.002), (0.046, 0.000), (0.092, 0.002),
                  (0.100, -0.036), (0.166, -0.030), (0.168, 0.034)], 0.026, metal, 0.002)
    body.outline([(-0.026, 0.034), (0.170, 0.034), (0.170, 0.078), (0.010, 0.080), (-0.026, 0.072)], 0.030, metal, 0.004)
    body.outline([(0.020, 0.044), (0.036, 0.044), (0.044, 0.062), (0.020, 0.062)], 0.010, metal, 0.001, y=-0.017)
    body.tube([(0.010, 0.006), (0.030, 0.0075), (0.036, 0.0075), (0.038, 0.005)], 0.056, metal, 16, y=-0.020)
    body.box((0.062, 0.128), (0.044, 0.066), 0.002, rubber, 0.0004, y=-0.0155)
    body.rail(-0.024, 0.168, 0.078, metal)
    for x, z in ((-0.018, 0.024), (0.160, 0.026), (0.050, 0.014), (0.028, 0.014)):
        body.pin(x, z, 0.0035, 0.030, metal)
    body.pin(0.112, 0.012, 0.006, 0.030, metal)
    # Grip and trigger guard
    body.outline([(-0.008, 0.004), (0.030, 0.003), (0.028, -0.018), (0.014, -0.050), (0.006, -0.094),
                  (-0.030, -0.092), (-0.028, -0.060), (-0.014, -0.022)], 0.026, polymer, 0.006)
    for i in range(6):
        z = -0.034 - i * 0.009
        body.box((-0.027 + i * -0.0004, 0.010 - i * 0.001), (z, z + 0.004), 0.0275, rubber, 0.0006)
    body.outline([(0.030, 0.002), (0.034, -0.026), (0.040, -0.030), (0.086, -0.030), (0.096, -0.026),
                  (0.096, -0.021), (0.084, -0.025), (0.042, -0.025), (0.038, -0.022), (0.035, 0.002)], 0.012, metal, 0.0008)
    # Barrel, gas block, suppressor
    body.tube([(0.168, 0.009), (0.420, 0.009), (0.422, 0.0078), (0.470, 0.0078)], bore, metal)
    suppressor(body, 0.458, 0.622, bore, 0.0185)
    # Quad-rail handguard
    body.outline([(0.170, bore - 0.024), (0.362, bore - 0.024), (0.362, bore + 0.022), (0.170, bore + 0.022)], 0.040, metal, 0.006)
    body.rail(0.172, 0.360, 0.078, metal)
    x = 0.178
    while x < 0.350:
        body.box((x, x + 0.006), (bore - 0.0315, bore - 0.023), 0.021, metal, 0.0005)
        for side in (-1, 1):
            body.box((x, x + 0.006), (bore - 0.0105, bore + 0.0105), 0.009, metal, 0.0005, y=side * 0.023)
        x += 0.011
    # Front sight tower
    body.box((0.374, 0.404), (bore - 0.013, bore + 0.013), 0.022, metal, 0.003)
    body.outline([(0.372, bore + 0.010), (0.406, bore + 0.010), (0.399, 0.114), (0.391, 0.114)], 0.007, metal, 0.001)
    for side in (-1, 1):
        body.outline([(0.389, 0.108), (0.401, 0.108), (0.403, 0.122), (0.388, 0.122)], 0.0025, metal, 0.0006, y=side * 0.006)
    body.pin(0.392, bore - 0.017, 0.005, 0.006, metal)
    # Magnifier behind the sight, laser box and light on the handguard
    body.box((-0.020, 0.018), (0.0865, 0.112), 0.018, metal, 0.002)
    body.tube([(-0.040, 0.0135), (-0.038, 0.0160), (-0.016, 0.0160), (-0.012, 0.0145), (0.012, 0.0145), (0.016, 0.0168), (0.028, 0.0168), (0.030, 0.0150)], 0.126, metal, 28)
    for x in (-0.0403, 0.0299):
        body.tube([(x, 0.0125), (x + 0.0004, 0.0125)], 0.126, "MI_GunLens", 24)
    rail_box(body, 0.276, 0.0865)
    torch(body, 0.262, bore, -0.040)
    # Buffer tube and stock
    body.tube([(-0.205, 0.0135), (-0.202, 0.0145), (-0.034, 0.0145)], bore, metal)
    body.tube([(-0.040, 0.019), (-0.032, 0.019)], bore, metal)
    body.outline([(-0.268, 0.070), (-0.250, 0.078), (-0.110, 0.077), (-0.094, 0.068), (-0.094, 0.044),
                  (-0.112, 0.034), (-0.140, 0.030), (-0.252, 0.036), (-0.268, 0.034)], 0.036, polymer, 0.006)
    body.outline([(-0.268, 0.050), (-0.244, 0.050), (-0.240, -0.052), (-0.262, -0.058)], 0.030, polymer, 0.005)
    body.outline([(-0.250, -0.030), (-0.250, -0.054), (-0.120, 0.022), (-0.104, 0.040), (-0.140, 0.040)], 0.020, polymer, 0.004)
    body.outline([(-0.279, 0.078), (-0.266, 0.079), (-0.258, -0.062), (-0.271, -0.066)], 0.034, rubber, 0.004)
    # Holographic sight: base, hood with an open window, glass, reticle
    body.box((0.034, 0.132), (0.0865, 0.104), 0.030, metal, 0.003)
    body.outline([(0.036, 0.102), (0.094, 0.102), (0.090, 0.121), (0.082, 0.126), (0.036, 0.116)], 0.032, metal, 0.004)
    for side in (-1, 1):
        body.outline([(0.090, 0.102), (0.132, 0.102), (0.128, 0.150), (0.100, 0.152), (0.090, 0.136)], 0.004, metal, 0.0012, y=side * 0.0205)
    body.box((0.100, 0.129), (0.148, 0.153), 0.045, metal, 0.0015)
    body.box((0.115, 0.117), (0.103, 0.149), 0.037, "MI_GunGlass", 0)
    body.pin(0.052, 0.108, 0.005, 0.036, rubber)
    body.pin(0.072, 0.110, 0.005, 0.036, rubber)
    body.tube([(0.1125, 0.0007), (0.1130, 0.0007)], 0.133, "MI_GunReticle", 12)
    body.build(out)

    magazine = Part("W01_Magazine", (0.132, 0, -0.020))
    left, right = [], []
    for i in range(9):                                  # gentle forward curve
        z = 0.000 - i * 0.0185
        bend = 0.024 * (i / 8) ** 2
        left.append((0.104 + bend, z + bend * 0.12))
        right.append((0.162 + bend, z + bend * 0.35))
    magazine.outline(left + right[::-1], 0.022, polymer, 0.002)
    for k in (0.3, 0.7):
        ribs = [(l[0] + (r[0] - l[0]) * (k - 0.03), l[1] + (r[1] - l[1]) * k) for l, r in zip(left[3:], right[3:])]
        ribs += [(l[0] + (r[0] - l[0]) * (k + 0.03), l[1] + (r[1] - l[1]) * k) for l, r in zip(left[3:], right[3:])][::-1]
        magazine.outline(ribs, 0.0242, polymer, 0.0006)
    end_l, end_r = left[-1], right[-1]
    magazine.outline([(end_l[0] - 0.003, end_l[1] + 0.004), (end_r[0] + 0.003, end_r[1] + 0.004),
                      (end_r[0] + 0.004, end_r[1] - 0.008), (end_l[0] - 0.002, end_l[1] - 0.008)], 0.026, polymer, 0.0015)
    magazine.build(out)

    pull = Part("W01_Trigger", (0.058, 0, 0.002))
    pull.outline([(0.054, 0.004), (0.062, 0.004), (0.060, -0.008), (0.063, -0.018), (0.059, -0.019), (0.054, -0.008)], 0.007, metal, 0.0008)
    pull.build(out)

    charging = Part("W01_ChargingHandle", (-0.022, 0, 0.070))
    charging.box((-0.036, -0.022), (0.066, 0.074), 0.048, metal, 0.002)
    charging.build(out)

    socket(out, "Muzzle", (0.624, 0, bore))
    socket(out, "LeftHandIK", (0.270, 0, bore - 0.032))
    socket(out, "OpticMount", (0.080, 0, 0.0865))
    socket(out, "ShellEject", (0.095, -0.017, 0.055), -90)
    socket(out, "Sight", (0.112, 0, 0.133))


# ---------------------------------------------------------------- DMR-762
def dmr():
    out = new_collection("SK_W02_DMR762")
    metal, tan, rubber = "MI_GunMetal", "MI_GunTan", "MI_GunRubber"
    bore = 0.060

    body = Part("W02_Body")
    body.outline([(-0.032, 0.036), (-0.032, 0.020), (-0.012, 0.002), (0.050, 0.000), (0.092, 0.002),
                  (0.100, -0.034), (0.188, -0.028), (0.192, 0.036)], 0.030, tan, 0.002)
    body.outline([(-0.028, 0.036), (0.194, 0.036), (0.194, 0.084), (0.010, 0.086), (-0.028, 0.077)], 0.034, tan, 0.004)
    body.outline([(0.026, 0.046), (0.044, 0.046), (0.052, 0.066), (0.026, 0.066)], 0.010, tan, 0.001, y=-0.019)
    body.box((0.072, 0.150), (0.046, 0.071), 0.002, metal, 0.0004, y=-0.0175)
    body.rail(-0.026, 0.192, 0.084, metal)
    for x, z in ((-0.020, 0.026), (0.180, 0.028), (0.054, 0.014), (0.030, 0.014)):
        body.pin(x, z, 0.0038, 0.034, metal)
    body.pin(0.122, 0.014, 0.0065, 0.034, metal)
    grip(body, rubber)
    guard(body, 0.036, 0.100, 0.003, 0.034)
    # Long handguard with slots along its sides, full-length rail on top
    body.outline([(0.194, 0.030), (0.505, 0.034), (0.505, 0.084), (0.194, 0.084)], 0.044, tan, 0.010)
    body.rail(0.196, 0.503, 0.084, metal)
    for i in range(6):
        x = 0.216 + i * 0.047
        body.box((x, x + 0.034), (0.055, 0.063), 0.0446, rubber, 0)
        body.box((x, x + 0.034), (0.0405, 0.0445), 0.0390, rubber, 0)
    body.tube([(0.190, 0.0100), (0.505, 0.0100), (0.507, 0.0088), (0.560, 0.0088)], bore, metal)
    suppressor(body, 0.548, 0.768, bore, 0.0200, tan)
    # Scope with a small red dot on top
    scope(body, -0.030, 0.236, 0.134, 0.0150, 0.0205, 0.0170, 0.104, (0.062, 0.146), 0.0925)
    body.box((0.130, 0.162), (0.150, 0.158), 0.022, metal, 0.0012)
    dot_sight(body, 0.124, 0.157, size=0.85)
    # Precision stock: tube, body, cheek rest, butt pad with its adjusters
    body.tube([(-0.150, 0.0150), (-0.034, 0.0150)], bore, metal)
    body.outline([(-0.282, 0.078), (-0.262, 0.081), (-0.110, 0.081), (-0.088, 0.070), (-0.088, 0.044), (-0.150, 0.032), (-0.196, -0.018),
                  (-0.232, -0.046), (-0.282, -0.050)], 0.034, tan, 0.006)
    body.outline([(-0.246, 0.012), (-0.186, 0.030), (-0.210, -0.004), (-0.246, -0.020)], 0.0346, rubber, 0)
    body.outline([(-0.252, 0.086), (-0.246, 0.101), (-0.124, 0.101), (-0.112, 0.090), (-0.120, 0.084)], 0.036, tan, 0.006)
    body.pin(-0.160, 0.066, 0.0095, 0.046, metal, sides=20)
    body.pin(-0.250, 0.060, 0.0095, 0.046, metal, sides=20)
    body.box((-0.294, -0.280), (-0.030, 0.062), 0.016, metal, 0.001)
    body.outline([(-0.312, 0.080), (-0.294, 0.082), (-0.290, -0.060), (-0.306, -0.064)], 0.036, rubber, 0.005)
    bipod(out, body, "W02", 0.410, 0.014, 0.205)
    body.box((0.392, 0.428), (0.026, 0.036), 0.026, metal, 0.0015)
    body.build(out)

    magazine = Part("W02_Magazine", (0.144, 0, -0.020))
    magazine.outline([(0.106, 0.0), (0.184, 0.0), (0.190, -0.060), (0.202, -0.118), (0.122, -0.128), (0.110, -0.060)], 0.025, tan, 0.002)
    for k in range(3):
        magazine.outline([(0.120 + k * 0.021, -0.044), (0.127 + k * 0.021, -0.044), (0.140 + k * 0.021, -0.114), (0.133 + k * 0.021, -0.114)], 0.0268, tan, 0.0006)
    magazine.outline([(0.118, -0.122), (0.206, -0.111), (0.208, -0.123), (0.120, -0.134)], 0.029, rubber, 0.0015)
    magazine.build(out)
    trigger(out, "W02", 0.062, 0.002)
    charging = Part("W02_ChargingHandle", (-0.024, 0, 0.074))
    charging.box((-0.040, -0.024), (0.069, 0.078), 0.054, metal, 0.002)
    charging.build(out)

    socket(out, "Muzzle", (0.770, 0, bore))
    socket(out, "LeftHandIK", (0.330, 0, 0.032))
    socket(out, "OpticMount", (0.104, 0, 0.0925))
    socket(out, "ShellEject", (0.110, -0.019, 0.058), -90)
    socket(out, "Sight", (-0.030, 0, 0.134))


# ---------------------------------------------------------------- MP9-C
def smg():
    out = new_collection("SK_W03_MP9C")
    metal, polymer, rubber = "MI_GunMetal", "MI_GunPolymer", "MI_GunRubber"
    bore = 0.046

    body = Part("W03_Body")
    body.outline([(-0.082, 0.060), (-0.080, 0.026), (-0.060, 0.016), (-0.020, 0.008), (0.048, 0.006), (0.112, 0.006), (0.120, 0.012),
                  (0.196, 0.014), (0.202, 0.022), (0.202, 0.058), (0.196, 0.066), (-0.070, 0.070)], 0.032, polymer, 0.005)
    body.outline([(-0.066, 0.068), (0.150, 0.068), (0.146, 0.080), (-0.058, 0.080)], 0.024, metal, 0.003)
    body.rail(-0.050, 0.140, 0.079, metal)
    body.box((0.050, 0.096), (0.040, 0.057), 0.0326, rubber, 0.0003)
    for i in range(5):
        body.box((0.134 + i * 0.011, 0.139 + i * 0.011), (0.024, 0.056), 0.0336, polymer, 0.0006)
    for x, z in ((-0.056, 0.030), (-0.010, 0.022), (0.112, 0.022)):
        body.pin(x, z, 0.0042, 0.0335, metal)
    body.outline([(0.000, 0.034), (0.016, 0.034), (0.016, 0.040), (0.000, 0.040)], 0.037, metal, 0.0008)
    # The magazine runs through the grip
    body.outline([(-0.016, 0.010), (0.036, 0.010), (0.034, -0.030), (0.029, -0.036), (0.031, -0.060), (0.026, -0.066), (0.024, -0.094),
                  (-0.026, -0.092), (-0.022, -0.050), (-0.020, -0.012)], 0.029, polymer, 0.006)
    for i in range(6):
        body.box((-0.0185, 0.022), (-0.036 - i * 0.008, -0.032 - i * 0.008), 0.0304, rubber, 0.0006)
    guard(body, 0.034, 0.100, 0.010, 0.036, polymer, 0.013)
    # Front grip, suppressor, sight
    body.outline([(0.142, 0.016), (0.178, 0.016), (0.174, -0.010), (0.177, -0.058), (0.172, -0.066), (0.150, -0.066), (0.145, -0.058), (0.148, -0.010)], 0.027, polymer, 0.006)
    for i in range(5):
        body.box((0.1465, 0.1755), (-0.022 - i * 0.008, -0.018 - i * 0.008), 0.0282, rubber, 0.0006)
    body.tube([(0.200, 0.0125), (0.216, 0.0125), (0.217, 0.0080), (0.226, 0.0080)], bore, metal)
    suppressor(body, 0.222, 0.386, bore, 0.0170)
    dot_sight(body, 0.018, 0.0875)
    # Wire stock, folded out
    for side in (-1, 1):
        y = side * 0.0135
        body.tube([(-0.262, 0.0033), (-0.070, 0.0033)], 0.052, metal, 12, y=y)
        body.outline([(-0.262, 0.0553), (-0.262, 0.0487), (-0.206, 0.016), (-0.200, 0.020), (-0.246, 0.0553)], 0.0060, metal, 0.0012, y=y)
    body.box((-0.090, -0.074), (0.028, 0.062), 0.034, metal, 0.002)
    body.outline([(-0.272, 0.068), (-0.260, 0.068), (-0.254, -0.030), (-0.266, -0.034)], 0.031, rubber, 0.003)
    body.build(out)

    magazine = Part("W03_Magazine", (0.004, 0, -0.060))
    magazine.outline([(-0.014, -0.010), (0.022, -0.010), (0.013, -0.186), (-0.023, -0.186)], 0.021, polymer, 0.002)
    for i in range(4):
        z = -0.112 - i * 0.017
        magazine.pin(-0.0010 + (z + 0.1) * 0.05, z, 0.0022, 0.0214, "MI_GunBrass", sides=10)
    magazine.outline([(-0.026, -0.183), (0.017, -0.183), (0.018, -0.193), (-0.026, -0.193)], 0.026, rubber, 0.0015)
    magazine.build(out)
    trigger(out, "W03", 0.060, 0.008)
    charging = Part("W03_ChargingHandle", (-0.066, 0, 0.074))
    charging.box((-0.090, -0.066), (0.070, 0.078), 0.030, metal, 0.0018)
    charging.build(out)

    socket(out, "Muzzle", (0.388, 0, bore))
    socket(out, "LeftHandIK", (0.161, 0, -0.022))
    socket(out, "OpticMount", (0.040, 0, 0.0875))
    socket(out, "ShellEject", (0.072, -0.018, 0.049), -90)
    socket(out, "Sight", (0.050, 0, 0.1095))


# ---------------------------------------------------------------- LMG-249
def lmg():
    out = new_collection("SK_W04_LMG249")
    metal, polymer, rubber, green, brass = "MI_GunMetal", "MI_GunPolymer", "MI_GunRubber", "MI_GunGreen", "MI_GunBrass"
    bore = 0.060

    body = Part("W04_Body")
    body.outline([(-0.108, 0.072), (-0.108, 0.018), (-0.070, 0.004), (0.150, 0.002), (0.262, 0.010), (0.262, 0.082), (-0.090, 0.084)], 0.040, metal, 0.003)
    body.box((-0.060, 0.240), (0.020, 0.030), 0.0445, metal, 0.002)
    for x, z in ((-0.094, 0.040), (-0.050, 0.012), (0.080, 0.012), (0.200, 0.016), (0.246, 0.050), (0.030, 0.050), (0.140, 0.064)):
        body.pin(x, z, 0.0042, 0.0418, metal)
    # Rail for the bolt handle on the right, ejection port below it
    body.box((-0.020, 0.200), (0.052, 0.060), 0.004, rubber, 0.0006, y=-0.0205)
    body.box((0.060, 0.120), (0.034, 0.047), 0.003, rubber, 0.0004, y=-0.0205)
    # Feed tray and cover
    body.box((0.012, 0.142), (0.079, 0.088), 0.068, metal, 0.002, y=0.010)
    body.outline([(-0.070, 0.086), (0.196, 0.086), (0.196, 0.098), (0.150, 0.112), (-0.030, 0.112), (-0.070, 0.098)], 0.044, metal, 0.004)
    body.rail(-0.030, 0.150, 0.111, metal)
    # Sight on the cover
    body.box((0.028, 0.094), (0.1195, 0.129), 0.026, metal, 0.002)
    body.tube([(0.018, 0.0170), (0.020, 0.0190), (0.040, 0.0190), (0.044, 0.0175), (0.082, 0.0175), (0.088, 0.0200), (0.106, 0.0200), (0.108, 0.0185)], 0.146, metal, 32)
    for x in (0.0176, 0.1078):
        body.tube([(x, 0.0160), (x + 0.0005, 0.0160)], 0.146, "MI_GunLens", 28)
    upright(body, 0.062, 0, 0.160, 0.171, 0.0085, metal)
    body.pin(0.062, 0.146, 0.0085, 0.050, metal)
    # Grip, guard, stock
    grip(body, polymer, x=-0.004)
    guard(body, 0.034, 0.098, 0.004, 0.034)
    body.outline([(-0.106, 0.076), (-0.150, 0.072), (-0.330, 0.078), (-0.340, 0.070), (-0.336, -0.052), (-0.322, -0.056), (-0.300, -0.040),
                  (-0.250, 0.000), (-0.170, 0.014), (-0.106, 0.014)], 0.036, green, 0.007)
    body.outline([(-0.290, 0.050), (-0.200, 0.050), (-0.190, 0.034), (-0.250, 0.022), (-0.290, -0.006)], 0.0366, rubber, 0)
    body.outline([(-0.352, 0.080), (-0.336, 0.081), (-0.332, -0.058), (-0.346, -0.062)], 0.038, rubber, 0.005)
    # Barrel with a finned part, gas tube, handguard, front sight, flash hider
    body.tube([(0.256, 0.0135), (0.300, 0.0135), (0.302, 0.0105), (0.560, 0.0100), (0.562, 0.0085), (0.664, 0.0085)], bore, metal)
    for i in range(16):
        x = 0.306 + i * 0.008
        body.tube([(x, 0.0125), (x + 0.0035, 0.0125)], bore, metal, 24)
    body.tube([(0.256, 0.0100), (0.520, 0.0100), (0.522, 0.0125), (0.556, 0.0125), (0.558, 0.0090)], 0.028, metal)
    body.outline([(0.530, 0.020), (0.556, 0.020), (0.554, 0.070), (0.532, 0.070)], 0.020, metal, 0.002)
    body.outline([(0.262, 0.000), (0.440, 0.006), (0.448, 0.014), (0.448, 0.040), (0.262, 0.044)], 0.054, green, 0.008)
    for i in range(6):
        body.box((0.284 + i * 0.026, 0.296 + i * 0.026), (0.018, 0.034), 0.0546, rubber, 0)
    body.outline([(0.596, 0.056), (0.618, 0.056), (0.612, 0.104), (0.604, 0.104)], 0.007, metal, 0.001)
    body.tube([(0.594, 0.0125), (0.620, 0.0125)], bore, metal, 20)
    body.tube([(0.660, 0.0095), (0.664, 0.0120), (0.706, 0.0120), (0.710, 0.0105)], bore, metal, 24)
    for side in (-1, 1):
        body.box((0.674, 0.698), (bore - 0.003, bore + 0.003), 0.001, rubber, 0, y=side * 0.0122)
    body.tube([(0.7098, 0.0060), (0.7104, 0.0060)], bore, rubber)
    # Carry handle
    body.outline([(0.262, 0.064), (0.276, 0.064), (0.282, 0.120), (0.272, 0.122)], 0.010, metal, 0.0015, y=-0.004)
    body.tube([(0.262, 0.0100), (0.266, 0.0120), (0.366, 0.0120), (0.372, 0.0095)], 0.128, polymer, 20, y=-0.004)
    for i in range(6):
        body.tube([(0.280 + i * 0.014, 0.0130), (0.285 + i * 0.014, 0.0130)], 0.128, polymer, 20, y=-0.004)
    bipod(out, body, "W04", 0.478, 0.000, 0.215)
    body.box((0.462, 0.494), (0.014, 0.026), 0.022, metal, 0.0015)
    body.build(out)

    # Box of 200 with the belt that climbs into the feed tray
    magazine = Part("W04_Magazine", (0.076, 0.010, -0.004))
    magazine.box((0.000, 0.158), (-0.152, -0.004), 0.086, green, 0.006, y=0.016)
    magazine.box((-0.004, 0.162), (-0.026, -0.018), 0.090, green, 0.002, y=0.016)
    for i in range(4):
        magazine.box((0.022 + i * 0.034, 0.034 + i * 0.034), (-0.140, -0.034), 0.0895, green, 0.002, y=0.016)
    magazine.box((0.060, 0.098), (-0.060, -0.030), 0.096, metal, 0.002, y=0.016)
    path = [(0.044, -0.004), (0.050, 0.010), (0.054, 0.024), (0.056, 0.038), (0.056, 0.052), (0.054, 0.066), (0.050, 0.080), (0.043, 0.093), (0.032, 0.0935), (0.021, 0.0935)]
    for y, z in path:
        magazine.tube([(0.050, 0.0040), (0.052, 0.0048), (0.094, 0.0048), (0.098, 0.0030), (0.104, 0.0030)], z, brass, 14, y=y)
        magazine.tube([(0.104, 0.0029), (0.112, 0.0020), (0.117, 0.0006)], z, brass, 12, y=y)
        magazine.tube([(0.066, 0.0056), (0.074, 0.0056)], z, metal, 10, y=y)
    magazine.build(out)
    trigger(out, "W04", 0.062, 0.002)
    charging = Part("W04_ChargingHandle", (0.170, -0.022, 0.056))
    charging.box((0.158, 0.182), (0.050, 0.062), 0.010, metal, 0.0015, y=-0.026)
    charging.pin(0.170, 0.056, 0.0065, 0.030, metal, y=-0.044)
    charging.build(out)

    socket(out, "Muzzle", (0.712, 0, bore))
    socket(out, "LeftHandIK", (0.340, 0, 0.002))
    socket(out, "OpticMount", (0.060, 0, 0.1195))
    socket(out, "ShellEject", (0.090, -0.022, 0.040), -90)
    socket(out, "Sight", (0.018, 0, 0.146))


# ---------------------------------------------------------------- .338
def sniper():
    out = new_collection("SK_W05_Sniper338")
    metal, polymer, rubber, green = "MI_GunMetal", "MI_GunPolymer", "MI_GunRubber", "MI_GunGreen"
    scale = 1.18 / 416                                  # the sheet's right view: 416 px for 118 cm

    def px(*points):
        return [((x - 512) * scale, (384 - y) * scale) for x, y in points]

    def at(x, y):
        return px((x, y))[0]

    def block(part, x, y, width, slot, bevel=0.0012, side=0.0):
        part.box((at(x[0], 0)[0], at(x[1], 0)[0]), (at(0, y[1])[1], at(0, y[0])[1]), width, slot, bevel, side)

    bore = at(0, 360)[1]
    body = Part("W05_Body")
    # Chassis from the grip to the front, in one piece
    body.outline(px((505, 369), (528, 366), (546, 364), (622, 362), (668, 366), (668, 373), (606, 373), (604, 386), (584, 388), (566, 394),
                    (558, 396), (554, 388), (536, 387), (528, 384), (505, 382)), 0.044, green, 0.004)
    body.outline(px((606, 372), (664, 370), (666, 379), (608, 386)), 0.0465, polymer, 0.004)
    body.outline(px((560, 370), (600, 370), (600, 382), (572, 388), (560, 384)), 0.047, green, 0.003)
    for x, y in ((512, 375), (596, 378), (563, 366)):
        body.pin(*at(x, y), 0.0045, 0.0475, metal)
    # Action with the ejection port, rail on top
    body.tube([(at(528, 0)[0], 0.0130), (at(530, 0)[0], 0.0165), (at(622, 0)[0], 0.0165)], bore, metal, 32)
    block(body, (563, 598), (354, 361), 0.0338, rubber, 0.0005)
    block(body, (548, 624), (349, 353), 0.022, metal, 0.002)
    body.rail(at(548, 0)[0], at(726, 0)[0], at(0, 350)[1], metal)
    # Handguard with slots
    body.outline(px((622, 351), (726, 351), (726, 371), (668, 371), (622, 366)), 0.046, green, 0.007)
    for i in range(4):
        x = 648 + i * 20
        block(body, (x, x + 15), (357, 361), 0.0466, rubber, 0)
        block(body, (x, x + 15), (352, 353.6), 0.0440, rubber, 0)
        if i:
            block(body, (x, x + 15), (366.4, 368), 0.0440, rubber, 0)
    x = 674
    while x < 724:
        block(body, (x, x + 2.2), (371, 374), 0.021, metal, 0.0005)
        x += 4
    # Fluted barrel and a brake with open ports
    body.tube([(at(620, 0)[0], 0.0145), (at(728, 0)[0], 0.0140), (at(780, 0)[0], 0.0130)], bore, metal, 32)
    for i in range(6):
        angle = math.pi / 3 * i + math.pi / 6
        body.tube([(at(731, 0)[0], 0.0024), (at(776, 0)[0], 0.0022)], bore + 0.0125 * math.sin(angle), rubber, 8, y=0.0125 * math.cos(angle))
    body.tube([(at(779, 0)[0], 0.0140), (at(781, 0)[0], 0.0170), (at(788, 0)[0], 0.0170), (at(789, 0)[0], 0.0150)], bore, metal, 28)
    for x in (789, 796.5, 804):
        block(body, (x, x + 3.6), (353, 367), 0.044, metal, 0.002)
    for y in ((352.6, 354.8), (365.2, 367.4)):
        block(body, (788, 807.6), y, 0.044, metal, 0.0015)
    body.tube([(at(807.4, 0)[0], 0.0065), (at(807.8, 0)[0], 0.0065)], bore, rubber)
    # Grip, guard, magazine catch
    body.outline(px((508, 383), (532, 383), (531, 400), (524, 406), (523, 412), (517, 422), (515, 434), (491, 428), (497, 412), (508, 398), (509, 388)), 0.031, polymer, 0.007)
    for i in range(8):
        y, shift = 396 + i * 4, i * -1.9
        body.outline(px((509 + shift, y), (524 + shift, y), (523 + shift, y + 2), (508 + shift, y + 2)), 0.0325, rubber, 0.0006)
    guard(body, at(531, 0)[0], at(558, 0)[0], at(0, 388)[1], 0.042, green, 0.016)
    body.outline(px((557, 394), (560, 394), (559, 405), (556, 406)), 0.012, metal, 0.001)
    # Folding hinge, skeleton stock, cheek rest, butt pad, rear foot
    block(body, (492, 502), (368, 383), 0.046, metal, 0.003)
    body.outline(px((416, 369), (504, 369), (504, 382), (478, 382), (466, 396), (464, 401), (466, 409), (440, 412), (438, 418), (417, 418)), 0.032, green, 0.005)
    body.outline(px((457, 375), (470, 375), (473, 379), (468, 386), (455, 386)), 0.0326, rubber, 0)
    for x, y in ((426, 377), (426, 384), (426, 392), (422, 404), (457, 404), (482, 375)):
        body.pin(*at(x, y), 0.0050, 0.0345, metal)
    body.outline(px((438, 390), (456, 390), (456, 396), (438, 396)), 0.040, metal, 0.002)
    body.outline(px((424, 351), (476, 351), (478, 356), (470, 363), (428, 363), (423, 356)), 0.044, polymer, 0.006)
    body.outline(px((437, 360), (458, 360), (456, 386), (442, 386)), 0.026, metal, 0.002)
    for y in (388, 403):
        body.tube([(at(408, 0)[0], 0.0060), (at(420, 0)[0], 0.0060)], at(0, y)[1], metal, 16)
    body.outline(px((393, 359), (411, 359), (412, 386), (411, 418), (393, 418), (395, 388)), 0.040, rubber, 0.006)
    x = at(430, 0)[0]
    for top, bottom, radius in ((416, 425, 0.0175), (425, 437, 0.0150), (437, 445, 0.0085), (444, 449, 0.0180)):
        upright(body, x, 0, at(0, bottom)[1], at(0, top)[1], radius, metal if radius != 0.0180 else rubber, 24)
    # Scope
    scope(body, at(509, 0)[0], at(660, 0)[0], at(0, 331)[1], 0.0170, 0.0265, 0.0345, at(582, 0)[0], (at(559, 0)[0], at(603, 0)[0]), at(0, 347)[1])
    bipod(out, body, "W05", at(696, 0)[0], at(0, 387)[1], 0.205)
    block(body, (690, 712), (373, 382), 0.026, metal, 0.002)
    body.build(out)

    magazine = Part("W05_Magazine", (*at(581, 0)[:1], 0, at(0, 390)[1]))
    magazine.outline(px((563, 386), (600, 380), (600, 417), (563, 421)), 0.026, metal, 0.002)
    for i in range(4):
        magazine.outline(px((568 + i * 8, 394), (571 + i * 8, 394), (571 + i * 8, 415), (568 + i * 8, 415)), 0.0274, metal, 0.0006)
    magazine.build(out)
    trigger(out, "W05", at(541, 0)[0], at(0, 388)[1])

    # The bolt slides back and its handle turns up, so it is one part around the bore
    bolt = Part("W05_Bolt", (at(545, 0)[0], 0, bore))
    bolt.tube([(at(524, 0)[0], 0.0085), (at(526, 0)[0], 0.0115), (at(562, 0)[0], 0.0115)], bore, metal, 24)
    bolt.outline(px((542, 358), (548, 358), (546, 372), (541, 372)), 0.012, metal, 0.002, y=-0.024)
    bolt.tube([(at(536, 0)[0], 0.0060), (at(538, 0)[0], 0.0088), (at(544, 0)[0], 0.0088), (at(546, 0)[0], 0.0060)], at(0, 376)[1], metal, 20, y=-0.036)
    bolt.outline(px((540, 366), (546, 366), (545, 377), (540, 377)), 0.016, metal, 0.002, y=-0.031)
    bolt.build(out)

    socket(out, "Muzzle", (at(809, 0)[0], 0, bore))
    socket(out, "LeftHandIK", at(640, 0)[:1] + (0,) + at(0, 382)[1:])
    socket(out, "OpticMount", (at(581, 0)[0], 0, at(0, 347)[1]))
    socket(out, "ShellEject", (at(580, 0)[0], -0.018, bore), -90)
    socket(out, "Sight", (at(509, 0)[0], 0, at(0, 331)[1]))


# ---------------------------------------------------------------- 12GA
def shotgun():
    out = new_collection("SK_W06_Shotgun")
    metal, polymer, rubber = "MI_GunMetal", "MI_GunPolymer", "MI_GunRubber"
    scale = 0.89 / 1447                                 # the sheet's right view: 1447 px for 89 cm

    def px(*points):
        return [((x - 480) * scale, (292 - y) * scale) for x, y in points]

    def at(x, y):
        return px((x, y))[0]

    bore = at(0, 203)[1]
    tube_z = at(0, 264)[1]

    body = Part("W06_Body")
    body.outline(px((436, 280), (452, 234), (548, 180), (893, 178), (893, 296), (840, 296), (800, 286), (560, 288)), 0.036, metal, 0.006)
    body.outline(px((628, 212), (706, 212), (706, 224), (628, 224)), 0.0375, rubber, 0.0005)
    body.rail(*[at(x, 0)[0] for x in (648, 888)], at(0, 176)[1], metal)
    body.outline(px((544, 184), (546, 146), (566, 132), (590, 138), (606, 156), (640, 156), (640, 184)), 0.022, metal, 0.002)
    body.pin(*at(571, 158), 0.004, 0.026, metal)
    # Grip and trigger guard
    body.outline(px((392, 288), (540, 288), (546, 330), (522, 352), (484, 470), (482, 498), (430, 500), (382, 482),
                    (424, 380), (418, 326), (388, 318)), 0.030, polymer, 0.006)
    for i in range(9):
        y = 366 + i * 13
        shift = i * -4.6
        body.outline(px((436 + shift, y), (508 + shift, y), (506 + shift, y + 6), (434 + shift, y + 6)), 0.0315, rubber, 0.0006)
    body.outline(px((544, 288), (548, 326), (572, 350), (620, 350), (668, 304), (690, 290), (672, 290), (616, 340),
                    (576, 340), (560, 322), (556, 288)), 0.014, metal, 0.0012)
    # Barrel over magazine tube, clamp, cap
    ends = [at(x, 0)[0] for x in (890, 1240, 1405, 1412, 1470, 1481)]
    body.tube([(ends[0], 0.0140), (ends[5], 0.0130)], bore, metal, 32)
    body.tube([(ends[5] - 0.0005, 0.0093), (ends[5] + 0.0004, 0.0093)], bore, rubber)
    body.tube([(ends[0], 0.0150), (ends[2], 0.0150)], tube_z, metal, 32)
    body.tube([(ends[2], 0.0170), (ends[3], 0.0185), (ends[4], 0.0185), (ends[5], 0.0160)], tube_z, metal, 24)
    body.outline(px((1282, 184), (1298, 184), (1300, 312), (1286, 312)), 0.016, metal, 0.002)
    body.outline(px((1390, 178), (1396, 140), (1406, 134), (1428, 134), (1440, 148), (1452, 178)), 0.012, metal, 0.0015)
    # Fore-end with ribs and a lower rail
    body.outline(px((893, 222), (980, 216), (1100, 210), (1240, 218), (1252, 232), (1252, 298), (1238, 302), (893, 300)), 0.046, polymer, 0.009)
    for i in range(13):
        x = 972 + i * 21
        body.outline(px((x, 226), (x + 9, 226), (x + 9, 298), (x, 298)), 0.048, polymer, 0.002)
        body.outline(px((x, 298), (x + 10, 298), (x + 10, 314), (x, 314)), 0.021, metal, 0.0006)
    # Stock: two struts, butt, cheek rest
    body.outline(px((444, 246), (448, 282), (128, 362), (104, 332)), 0.024, metal, 0.005)
    body.outline(px((36, 232), (92, 232), (104, 330), (150, 356), (124, 430), (52, 460)), 0.034, polymer, 0.006)
    body.outline(px((30, 230), (52, 230), (66, 458), (50, 462)), 0.036, rubber, 0.004)
    body.outline(px((132, 224), (392, 194), (402, 208), (330, 262), (290, 302), (210, 320), (160, 300), (136, 270)), 0.040, polymer, 0.006)
    body.outline(px((92, 240), (134, 236), (134, 252), (92, 256)), 0.020, metal, 0.002)
    # Red dot sight
    body.outline(px((684, 172), (684, 118), (784, 118), (784, 172)), 0.028, metal, 0.003)
    sight_z = at(0, 91)[1]
    front, back = at(800, 0)[0], at(672, 0)[0]
    ring(body, back, front, sight_z, 0.0175, 0.0140, metal)
    body.tube([(front - 0.010, 0.0142), (front - 0.009, 0.0142)], sight_z, "MI_GunGlass", 32)
    body.tube([(front - 0.0125, 0.0007), (front - 0.0120, 0.0007)], sight_z, "MI_GunReticle", 12)
    body.pin(at(744, 0)[0], sight_z, 0.0085, 0.010, metal, y=-0.021)
    body.tube([(at(724, 0)[0] - 0.007, 0.0075), (at(724, 0)[0] + 0.007, 0.0075)], sight_z + 0.021, metal, 16)
    # Six spare shells on the left side
    body.box((at(700, 0)[0], at(872, 0)[0]), (at(0, 272)[1], at(0, 226)[1]), 0.004, polymer, 0.001, y=0.0195)
    for i in range(6):
        x = at(716 + i * 28, 0)[0]
        upright(body, x, 0.029, at(0, 276)[1], at(0, 196)[1], 0.0082, "MI_GunShell")
        upright(body, x, 0.029, at(0, 286)[1], at(0, 274)[1], 0.0086, "MI_GunBrass")
    body.build(out)

    bolt = Part("W06_Bolt", (*at(792, 0)[:1], 0, at(0, 208)[1]))
    bolt.outline(px((722, 192), (862, 192), (862, 224), (722, 224)), 0.0385, "MI_GunMetal", 0.003)
    bolt.outline(px((812, 212), (828, 212), (828, 264), (816, 268)), 0.006, metal, 0.001, y=-0.021)
    bolt.build(out)

    pull = Part("W06_Trigger", (at(588, 0)[0], 0, at(0, 294)[1]))
    pull.outline(px((578, 288), (598, 288), (592, 306), (600, 326), (590, 328), (578, 306)), 0.007, metal, 0.0008)
    pull.build(out)

    socket(out, "Muzzle", (ends[5], 0, bore))
    socket(out, "LeftHandIK", (at(1080, 0)[0], 0, at(0, 306)[1]))
    socket(out, "OpticMount", (at(735, 0)[0], 0, at(0, 172)[1]))
    socket(out, "ShellEject", (at(792, 0)[0], -0.020, at(0, 208)[1]), -90)
    socket(out, "Sight", (front - 0.012, 0, sight_z))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for build in (m4a1, dmr, smg, lmg, sniper, shotgun):
        build()
    os.makedirs(os.path.dirname(BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(BLEND), compress=True)
    for collection in bpy.data.collections:
        print(collection.name, [o.name for o in collection.objects])


if __name__ == "__main__":
    main()
