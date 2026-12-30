"""Render the website's realistic pictures of the Cargo Ship level.

Run from the repository root, with Blender's Python module and Pillow installed:
    gcc -O3 -march=native -ffast-math -fopenmp docs/tools/sky.c -o /tmp/sky -lm
    python docs/tools/render_ship.py ship phone lanes ...      # no names: all views
Set SCALE=0.4 SAMPLES=16 for a quick look.
"""
import math
import os
import subprocess
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ship_model  # noqa: E402

SCALE = float(os.environ.get("SCALE", 1))
SAMPLES = int(os.environ.get("SAMPLES", 72))
OUT = os.environ.get("OUT", "docs/assets")
TEMP = tempfile.gettempdir()
SEA = -10.0
SUN = Vector((0.30, -0.86, 0.40)).normalized()
SKY_SIZE = (3072, 768)

# eye, target, horizontal field of view, picture size, sideways shift, upward shift
VIEWS = {
    "ship": ((104, -47, 4.0), (6, 0, 3), 55, (1920, 1080), -0.085, 0.05),
    "phone": ((104, -47, 4.0), (20, 0, 3), 37, (900, 1500), 0.0, -0.30),
    "lanes": ((22.6, -9.7, 1.72), (0, -8.9, 2.5), 76, (1920, 1080), 0, 0),
    "cranes": ((46, -17, 9), (8, 0, 9.5), 62, (1920, 1080), -0.06, 0),
    "bridge": ((-17.5, -8.6, 15.4), (30, 1.5, 2), 74, (1920, 1080), 0, 0),
    "helipad": ((-60, -17, 12.5), (-30, 0, 5.5), 62, (1920, 1080), -0.06, 0),
    "rail": ((-1.0, -12.4, 1.7), (6, -24, -9), 84, (1920, 1080), 0, 0),
}


def load_sky():
    raw = os.path.join(TEMP, "sky.raw")
    subprocess.run([os.path.join(TEMP, "sky"), raw, *map(str, SKY_SIZE), *map(str, SUN)], check=True)
    w, h = SKY_SIZE
    top = np.fromfile(raw, np.float32).reshape(h, w, 3)
    pixels = np.ones((h * 2, w, 4), np.float32)
    pixels[h:, :, :3] = top
    pixels[:h, :, :3] = top[2] * 0.6
    image = bpy.data.images.new("Sky", w, h * 2, float_buffer=True)
    image.colorspace_settings.name = "Linear Rec.709"
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


# ------------------------------------------------------------------ ocean
def cascade(size, seed, wind=12.0, longest=1e9, shortest=0.0, n=512):
    """One tile of a spectral ocean: height, sideways displacement and wave folding."""
    rng = np.random.default_rng(seed)
    k = np.fft.fftfreq(n, size / n) * 2 * np.pi
    kx, ky = np.meshgrid(k, k, indexing="ij")
    km = np.hypot(kx, ky)
    km[0, 0] = 1
    along = (kx * -0.80 + ky * 0.60) / km
    peak = 0.855 * 9.81 / wind ** 2 * 1.5
    spectrum = 0.0081 / 2 / km ** 4 * np.exp(-1.25 * (peak / km) ** 2) * (0.12 + 0.88 * along ** 2) * np.where(along < 0, 0.35, 1) / np.pi * 2
    wave = 2 * np.pi / km
    spectrum[(wave > longest) | (wave < shortest)] = 0
    spectrum[0, 0] = 0
    h = (rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n))) * np.sqrt(spectrum) * (2 * np.pi / size) * n * n
    real = lambda f: np.fft.ifft2(f).real.astype(np.float32)
    dx, dy = real(-1j * kx / km * h), real(-1j * ky / km * h)
    step = size / n
    grad = lambda f, axis: (np.roll(f, -1, axis) - np.roll(f, 1, axis)) / (2 * step)
    fold = (1 + 1.15 * grad(dx, 0)) * (1 + 1.15 * grad(dy, 1)) - 1.3225 * grad(dx, 1) * grad(dy, 0)
    return size, np.stack([real(h), dx, dy, fold], -1)


def sample(tile, x, y):
    size, data = tile
    n = data.shape[0]
    u, v = (x / size) % 1 * n, (y / size) % 1 * n
    i, j = u.astype(np.int32), v.astype(np.int32)
    fu, fv = (u - i)[..., None], (v - j)[..., None]
    i, j = i % n, j % n
    i1, j1 = (i + 1) % n, (j + 1) % n
    return (data[i, j] * (1 - fu) + data[i1, j] * fu) * (1 - fv) + (data[i, j1] * (1 - fu) + data[i1, j1] * fu) * fv


TILES = [cascade(397, 1, shortest=26), cascade(83, 2, longest=26, shortest=4.2), cascade(17.3, 3, longest=4.2, shortest=0.25)]


def ocean(eye, target, fov, material):
    """A sea surface whose grid follows the camera, so detail is even across the picture."""
    cols, rows = int(1500 * max(SCALE, 0.5)), int(1100 * max(SCALE, 0.5))
    height = eye[2] - SEA
    heading = math.atan2(target[1] - eye[1], target[0] - eye[0])
    spread = min(math.radians(fov) * 0.5 + 0.42, math.pi)
    angle = np.linspace(heading - spread, heading + spread, cols, dtype=np.float64)
    dist = height / np.tan(np.maximum(math.radians(80) * np.linspace(1, 0, rows) ** 1.7, math.atan(height / 14000)))
    dist = np.unique(dist)
    rows = len(dist)
    a, d = np.meshgrid(angle, dist, indexing="ij")
    x, y = eye[0] + np.cos(a) * d, eye[1] + np.sin(a) * d
    cell = np.maximum(np.gradient(dist)[None, :], d * (angle[1] - angle[0]))
    total = np.zeros((*x.shape, 4), np.float32)
    turn = [(1, 0), (0.86, 0.51), (0.64, -0.77)]
    fold = np.ones(x.shape, np.float32)
    for tile, (c, s), wavelength in zip(TILES, turn, (45, 11, 2.2)):
        weight = np.clip(1.8 - cell * 2.5 / wavelength, 0, 1)[..., None].astype(np.float32)
        got = sample(tile, x * c + y * s, -x * s + y * c) * weight
        total[..., 0] += got[..., 0]
        total[..., 1] += got[..., 1] * c - got[..., 2] * s
        total[..., 2] += got[..., 1] * s + got[..., 2] * c
        fold += (got[..., 3] - weight[..., 0])

    # Distance from the hull at the waterline, for the foam and the bow wave
    side = np.array(ship_model.outline(1.0, 60))
    line = np.concatenate([side, side[::-1] * (1, -1), side[:1]])
    near = (np.abs(x) < 110) & (np.abs(y) < 60)
    px, py = x[near], y[near]
    best = np.full(px.shape, 1e9)
    for p, q in zip(line[:-1], line[1:]):
        e = q - p
        t = np.clip(((px - p[0]) * e[0] + (py - p[1]) * e[1]) / max(e @ e, 1e-9), 0, 1)
        best = np.minimum(best, np.hypot(px - p[0] - t * e[0], py - p[1] - t * e[1]))
    gap = np.full(x.shape, 1e3)
    gap[near] = best
    # The wake leaves the bow at a shallow angle and widens towards the stern
    aft = np.clip(56 - x, 0, 400)
    arm = np.abs(np.abs(y) - (1.0 + 13 * (1 - np.exp(-aft / 9)) + aft * 0.13))
    crest = np.exp(-(arm / (0.9 + aft * 0.02)) ** 2) * np.exp(-aft / 45) * (x < 57)
    crest *= np.clip(0.65 + total[..., 0] * 0.8, 0.15, 1.3)
    foam = 1.1 * np.exp(-gap / 1.5) + 0.42 * np.exp(-gap / 5.5) + crest * 0.95
    foam += np.exp(-np.hypot(x - 55.5, y) / 3.0) * 0.9
    behind = np.clip(-55 - x, 0, 500)
    foam += (x < -55) * np.exp(-(y / (11 + behind * 0.05)) ** 4) * (0.35 + 0.6 * np.exp(-behind / 60))
    foam += np.clip((0.40 - fold) * 1.7, 0, 1.1)

    z = SEA + total[..., 0] * 1.25 + crest * (0.75 + total[..., 0] * 0.5) + np.exp(-np.hypot(x - 55.0, y) / 2.6) * 1.0
    co = np.stack([x + total[..., 1] * 1.1, y + total[..., 2] * 1.1, z], -1).reshape(-1, 3).astype(np.float32)
    index = np.arange(cols * rows).reshape(cols, rows)
    quads = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4)
    mesh = bpy.data.meshes.new("Sea")
    mesh.vertices.add(len(co))
    mesh.vertices.foreach_set("co", co.ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set("vertex_index", quads.ravel().astype(np.int32))
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(quads), bool))
    for name, value in (("foam", foam), ("lift", total[..., 0])):
        mesh.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", value.ravel().astype(np.float32))
    if mesh.polygons[len(quads) // 2].normal.z < 0:
        mesh.flip_normals()
    mesh.materials.append(material)
    obj = bpy.data.objects.new("Sea", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def sea_material(sky):
    n = ship_model.Nodes("Sea")
    foam = n.add("Attribute", {"attribute_name": "foam"}).outputs["Fac"]
    lift = n.add("Attribute", {"attribute_name": "lift"}).outputs["Fac"]
    far = n.add("CameraData").outputs["View Distance"]
    lace = n.add("TexVoronoi", {"feature": "DISTANCE_TO_EDGE"}, Vector=n.add("VectorMath", {"operation": "ADD"}, i0=n.position,
                 i1=n.add("TexNoise", Vector=n.position, Scale=0.9, Detail=8.0).outputs[1]).outputs[0], Scale=1.7).outputs[0]
    lace = n.math("SUBTRACT", 1.0, n.ramp(lace, 0.0, 0.26))
    grain = n.math("ADD", n.math("MULTIPLY", n.noise(0.9, 10, 0.74), 0.92), n.math("MULTIPLY", lace, 0.16))
    white = n.ramp(n.math("ADD", foam, grain), 0.98, 1.42)
    water = n.mix(n.ramp(lift, -0.7, 1.1), rgb(0.0035, 0.018, 0.026), rgb(0.010, 0.060, 0.068))
    water = n.mix(n.ramp(foam, 0.12, 1.1), water, rgb(0.045, 0.20, 0.21))
    ripples = n.math("ADD", n.noise(3.2, 4, 0.6), n.math("MULTIPLY", n.noise(9, 3, 0.6), 0.35))
    fade = n.add("MapRange", i0=far, i1=8.0, i2=130.0, i3=0.55, i4=0.0).outputs[0]
    bump = n.add("Bump", Strength=fade, Distance=0.05, Height=ripples).outputs[0]
    rough = n.add("MapRange", i0=far, i1=30.0, i2=1500.0, i3=0.05, i4=0.24).outputs[0]
    surface = n.add("BsdfPrincipled", Base_Color=water, Roughness=rough, IOR=1.33, Normal=bump).outputs[0]
    froth = n.add("BsdfPrincipled", Base_Color=rgb(0.70, 0.75, 0.75), Roughness=0.85, Normal=bump).outputs[0]
    surface = n.add("MixShader", i0=n.math("MULTIPLY", white, 0.93), i1=surface, i2=froth).outputs[0]
    # Distant water fades into the sky just above the horizon
    look = n.add("SeparateXYZ", i0=n.add("NewGeometry").outputs["Incoming"])
    flat = n.add("CombineXYZ", i0=n.math("MULTIPLY", look.outputs[0], -1.0), i1=n.math("MULTIPLY", look.outputs[1], -1.0), i2=0.012).outputs[0]
    haze = n.add("Emission", i0=n.add("TexEnvironment", {"image": sky}, Vector=flat).outputs[0], i1=0.57).outputs[0]
    amount = n.math("SUBTRACT", 1.0, n.math("EXPONENT", n.math("DIVIDE", far, -5200.0)))
    surface = n.add("MixShader", i0=amount, i1=surface, i2=haze).outputs[0]
    n.tree.links.new(surface, n.add("OutputMaterial").inputs[0])
    return n.mat


rgb = ship_model.rgb


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    materials = ship_model.build_materials()
    ship_model.add_all(scene, materials, os.path.abspath("SourceArt/M03/Export/M03_layout.json"),
                       os.path.abspath("Content/Strikepoint/UI/Fonts/BarlowSemiCondensed-Bold.ttf"))
    sky = load_sky()
    world = bpy.data.worlds.new("Sky")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    env = tree.nodes.new("ShaderNodeTexEnvironment")
    env.image = sky
    tree.links.new(env.outputs[0], tree.nodes["Background"].inputs[0])
    tree.nodes["Background"].inputs[1].default_value = 0.62
    world.cycles.sampling_method = "MANUAL"
    world.cycles.sample_map_resolution = 1024

    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = 4.6, (1.0, 0.77, 0.55), math.radians(1.2)
    sun.rotation_euler = SUN.to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(sun)

    scene.render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.samples, cycles.use_adaptive_sampling, cycles.adaptive_threshold = SAMPLES, True, 0.03
    cycles.use_denoising, cycles.denoiser = True, "OPENIMAGEDENOISE"
    cycles.max_bounces, cycles.diffuse_bounces, cycles.glossy_bounces = 5, 3, 3
    cycles.caustics_reflective = cycles.caustics_refractive = False
    cycles.sample_clamp_indirect = 6
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - High Contrast"
    scene.view_settings.exposure = 0.45
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.clip_end, camera.data.clip_start = 30000, 0.05
    scene.collection.objects.link(camera)
    scene.camera = camera
    return scene, sea_material(sky)


def main():
    names = sys.argv[1:] or list(VIEWS)
    scene, water = setup()
    camera = scene.camera
    for name in names:
        eye, target, fov, size, sx, sy = VIEWS[name]
        camera.location = eye
        camera.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        camera.data.sensor_fit = "HORIZONTAL"
        camera.data.angle = math.radians(fov)
        camera.data.shift_x, camera.data.shift_y = sx, sy
        scene.render.resolution_x, scene.render.resolution_y = (int(s * SCALE) for s in size)
        sea = ocean(eye, target, fov, water)
        path = os.path.join(TEMP, f"view-{name}.png")
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        bpy.data.meshes.remove(sea.data)
        Image.open(path).convert("RGB").save(os.path.join(OUT, f"view-{name}.webp"), quality=84, method=6)


main()
