"""Strikepoint: the materials of the two cities. Used by sp_build_cities.py inside the Unreal Editor.

M_City covers everything that is solid. Its instances only change numbers and textures (sp_city_surfaces.py).
"""
import glob
import os

import unreal

from sp_city_surfaces import DEFAULTS, SURFACES
from sp_ship_materials import add, code, done, finish_instance, fresh, instance, nodes, sampler, split, wire

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = "/Game/Strikepoint/Materials/City"
assets = unreal.EditorAssetLibrary
Out = unreal.MaterialProperty

# Mask: R lines, G tone, B dirt. Patch: the dirt channel again, metres wide and fixed in the world.
SURFACE_CODE = """
float patch = saturate((Patch.b * 0.65 + Patch2.b * 0.35 - 0.28) * 2.6);
float3 c = lerp(A.rgb, B.rgb, Mask.g);
c = lerp(c, LineColor.rgb, saturate(Mask.r * Lines));
float rust = Rust > 0.01 ? smoothstep(1.0 - Rust, 1.12 - Rust * 0.6, patch * 0.7 + Mask.r + Mask.b * 0.25) : 0.0;
c = lerp(c, lerp(float3(0.060, 0.026, 0.014), float3(0.19, 0.080, 0.034), Mask.g), rust);
float grime = saturate(Mask.b * 0.7 + patch * 0.45) * Dirt * 0.8;
c = lerp(c, A.rgb * 0.28, grime);
float moss = saturate((Up.z - 0.4) * 2.5) * patch * saturate(Mask.g + 0.25) * Moss;
c = lerp(c, lerp(float3(0.045, 0.060, 0.016), float3(0.085, 0.108, 0.030), Mask.g), moss);
float rough = lerp(Rough + (Mask.g - 0.5) * 0.10 * saturate(Bump * 4.0), 0.92, saturate(moss + rust * 0.8 + grime * 0.4));
return float4(c, saturate(rough));
"""


def import_textures(import_file):
    found = {}
    for path in sorted(glob.glob(os.path.join(HERE, "..", "Textures", "City", "T_*.png"))):
        texture = import_file(path, f"{FOLDER}/Textures")
        kind = texture.get_name()[-1]
        settings = unreal.TextureCompressionSettings
        texture.set_editor_property("srgb", kind == "D")
        texture.set_editor_property("compression_settings", {"N": settings.TC_NORMALMAP, "M": settings.TC_MASKS, "D": settings.TC_DEFAULT}[kind])
        if kind == "D":                                 # leaves must not vanish in the distance
            texture.set_editor_property("do_scale_mips_for_alpha_coverage", True)
            texture.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0.0, 0.0, 0.0, 0.4))
        assets.save_loaded_asset(texture)
        found[texture.get_name()] = texture
    return found


def make_surface(textures):
    m = fresh("M_City", FOLDER)
    value = {name: add(m, "ScalarParameter", -1400, 100 * i, parameter_name=name, default_value=default)
             for i, (name, default) in enumerate({**DEFAULTS, "Tile": 4.0}.items())}
    color = {name: add(m, "VectorParameter", -1400, -200 * (i + 1), parameter_name=name, default_value=unreal.LinearColor(0.3, 0.3, 0.3))
             for i, name in enumerate(("A", "B", "LineColor"))}
    metres = add(m, "TextureCoordinate", -2000, 0)
    world = add(m, "WorldPosition", -2000, 300)
    up = add(m, "VertexNormalWS", -2000, 500)
    uv = code(m, "return Metres / Tile;", 2, -1200, 0, Metres=metres, Tile=value["Tile"])
    # Walls take height as one side, floors the map's own axes
    wide = "float3 p = Pos * 0.01; float2 q = abs(Up.z) > 0.6 ? p.xy : float2(p.x + p.y, p.z); return q / %s;"
    mask = sampler(m, "TextureSampleParameter2D", textures["T_Concrete_M"], uv, -1000, 0, parameter_name="Mask")
    bump = sampler(m, "TextureSampleParameter2D", textures["T_Concrete_N"], uv, -1000, 250, parameter_name="Normal")
    patch = sampler(m, "TextureSample", textures["T_Concrete_M"], code(m, wide % "23.0", 2, -1200, 500, Pos=world, Up=up), -1000, 500)
    patch2 = sampler(m, "TextureSample", textures["T_Concrete_M"], code(m, wide % "7.3", 2, -1200, 750, Pos=world, Up=up), -1000, 750)
    look = code(m, SURFACE_CODE, 4, -600, 0, Mask=mask, Patch=patch, Patch2=patch2, Up=up, **color,
                **{name: value[name] for name in ("Lines", "Rust", "Dirt", "Moss", "Rough", "Bump")})
    normal = code(m, "return normalize(float3(Normal.xy * Bump, Normal.z));", 3, -600, 500, Normal=bump, Bump=value["Bump"])
    nodes.connect_material_property(split(m, look, "rgb", -300, 0), "", Out.MP_BASE_COLOR)
    nodes.connect_material_property(split(m, look, "a", -300, 150), "", Out.MP_ROUGHNESS)
    nodes.connect_material_property(value["Metal"], "", Out.MP_METALLIC)
    nodes.connect_material_property(normal, "", Out.MP_NORMAL)
    return done(m)


def make_plants(textures):
    m = fresh("M_CityPlants", FOLDER)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("opacity_mask_clip_value", 0.4)
    leaf = add(m, "TextureSample", -900, 0, texture=textures["T_Plants_D"], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    dull = code(m, "return lerp(dot(Leaf, float3(0.3, 0.6, 0.1)).xxx, Leaf, 0.82) * 0.85;", 3, -600, 0, Leaf=(leaf, "RGB"))
    glow = add(m, "Multiply", -350, 200, const_b=0.45)
    wire(dull, glow, "A")
    nodes.connect_material_property(dull, "", Out.MP_BASE_COLOR)
    nodes.connect_material_property(glow, "", Out.MP_SUBSURFACE_COLOR)
    nodes.connect_material_property(leaf, "A", Out.MP_OPACITY_MASK)
    nodes.connect_material_property(add(m, "Constant", -350, 350, r=0.8), "", Out.MP_ROUGHNESS)
    return done(m)


def make_water(name, color, ripple, strength):
    """Still water: a dark mirror with two layers of small waves."""
    m = fresh(name, FOLDER)
    world, time = add(m, "WorldPosition", -1600, 0), add(m, "Time", -1600, 200)
    layers = {}
    for key, size, x, y, row in (("RippleA", 6.1, 0.012, 0.006, 0), ("RippleB", 2.7, -0.014, 0.019, 300)):
        uv = code(m, f"return Pos.xy * 0.01 / {size} + float2({x}, {y}) * Time;", 2, -1300, row, Pos=world, Time=time)
        layers[key] = sampler(m, "TextureSample", ripple, uv, -1000, row)
    normal = code(m, f"return normalize(float3((RippleA.xy + RippleB.xy) * {strength}, 1.0));", 3, -600, 200, **layers)
    nodes.connect_material_property(add(m, "Constant3Vector", -400, 0, constant=unreal.LinearColor(*color)), "", Out.MP_BASE_COLOR)
    nodes.connect_material_property(add(m, "Constant", -400, 400, r=0.07), "", Out.MP_ROUGHNESS)
    nodes.connect_material_property(normal, "", Out.MP_NORMAL)
    return done(m)


def make_all(import_file):
    """Returns material slot name: material."""
    textures = import_textures(import_file)
    parent = make_surface(textures)
    palette = {"M_City_Plants": make_plants(textures)}
    ripple = unreal.load_asset("/Game/Strikepoint/Materials/Ship/Textures/T_Water_N")
    palette["M_City_Water"] = make_water("M_CityWater", (0.010, 0.026, 0.024), ripple, 0.10)
    palette["M_City_Pool"] = make_water("M_CityPool", (0.050, 0.180, 0.205), ripple, 0.22)
    for name, (family, tile, a, b, line, changes) in SURFACES.items():
        item = instance(f"MI_City_{name}", FOLDER, parent)
        for key, color in (("A", a), ("B", b), ("LineColor", line)):
            nodes.set_material_instance_vector_parameter_value(item, key, unreal.LinearColor(*color))
        for key, number in {**DEFAULTS, **changes, "Tile": tile}.items():
            nodes.set_material_instance_scalar_parameter_value(item, key, number)
        nodes.set_material_instance_texture_parameter_value(item, "Mask", textures[f"T_{family}_M"])
        nodes.set_material_instance_texture_parameter_value(item, "Normal", textures[f"T_{family}_N"])
        palette[f"M_City_{name}"] = finish_instance(item)
    return palette
