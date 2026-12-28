"""Strikepoint: the ship, sea and sky materials. Used by sp_import_art.py inside the Unreal Editor.

M_Ship covers every painted, wooden and steel surface. Its instances only change numbers and textures.
The materials are rebuilt on every run, so change them here and not in the editor.
"""
import glob
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = "/Game/Strikepoint/Materials/Ship"
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
nodes = unreal.MaterialEditingLibrary
Out = unreal.MaterialProperty

# Linear colour, then what differs from DEFAULTS. Tile is the size of one texture tile in metres.
DEFAULTS = {"Rust": 0.5, "Dirt": 0.6, "Wet": 0.0, "Vary": 0.0, "Rough": 0.42, "Metal": 0.0, "Spec": 0.5,
            "Plates": 0.0, "Bump": 0.75, "Tile": 4.0}
SURFACES = {
    "BoxA": ((0.29, 0.040, 0.026), {"Vary": 1.0, "Dirt": 0.7, "Rough": 0.48}),
    "BoxB": ((0.022, 0.085, 0.20), {"Vary": 1.0, "Dirt": 0.7, "Rough": 0.48}),
    "BoxC": ((0.040, 0.175, 0.165), {"Vary": 1.0, "Dirt": 0.7, "Rough": 0.48}),
    "BoxD": ((0.43, 0.135, 0.022), {"Vary": 1.0, "Dirt": 0.7, "Rough": 0.48}),
    "Hull": ((0.014, 0.036, 0.075), {"Plates": 1.0, "Rough": 0.36, "Bump": 0.3, "Tile": 7.0}),
    "Red": ((0.21, 0.030, 0.022), {"Plates": 1.0, "Rust": 0.62, "Dirt": 0.8, "Bump": 0.3, "Tile": 7.0}),
    "White": ((0.66, 0.665, 0.64), {"Rust": 0.34, "Dirt": 0.45, "Rough": 0.38}),
    "Yellow": ((0.60, 0.295, 0.022), {"Rust": 0.44, "Rough": 0.40}),
    "Grey": ((0.20, 0.215, 0.22), {}),
    "Green": ((0.032, 0.125, 0.070), {"Rust": 0.25, "Dirt": 0.5, "Rough": 0.6}),
    "Funnel": ((0.016, 0.055, 0.14), {"Rust": 0.25, "Dirt": 0.5}),
    "Orange": ((0.72, 0.115, 0.012), {"Rust": 0.05, "Dirt": 0.35, "Rough": 0.3}),
    "Mark": ((0.70, 0.70, 0.67), {"Rust": 0.52, "Dirt": 0.6}),
    "Line": ((0.62, 0.34, 0.03), {"Rust": 0.62, "Dirt": 0.8, "Rough": 0.6}),
    "Deck": ((0.098, 0.108, 0.100), {"Rust": 0.42, "Dirt": 0.0, "Wet": 1.0, "Plates": 0.5, "Rough": 0.66, "Tile": 5.0}),
    "Wood": ((0.36, 0.235, 0.13), {"Vary": 0.5, "Rust": 0.5, "Dirt": 0.8, "Rough": 0.75, "Tile": 1.1}),
    "Steel": ((0.30, 0.30, 0.29), {"Metal": 0.85, "Rust": 0.4, "Dirt": 0.5}),
    "Black": ((0.016, 0.017, 0.018), {"Rust": 0.4, "Dirt": 0.3, "Rough": 0.5}),
    "Rope": ((0.30, 0.24, 0.15), {"Rust": 0.0, "Rough": 0.9}),
    "Cable": ((0.05, 0.05, 0.05), {"Metal": 0.6, "Rust": 0.0, "Rough": 0.45}),
    "Glass": ((0.012, 0.022, 0.028), {"Rust": 0.0, "Dirt": 0.15, "Rough": 0.05, "Spec": 0.9, "Bump": 0.15}),
}
TEXTURES = {"Deck": "T_Deck", "Wood": "T_Wood"}         # the rest use T_Paint

SURFACE_CODE = """
// Each piece gets its own shade, so equal containers do not look equal
float3 c = Paint * lerp(1.0, lerp(0.55, 1.15, Rand.x), Vary);
c = lerp(c, dot(c, 0.333).xxx, Vary * Rand.y * 0.35);
c = lerp(c, c * 0.62 + 0.10, saturate(Mask.b * Macro.b * 1.3) * 0.32);       // bleached by the sun
c *= lerp(0.80, 1.08, Macro.b);
c = lerp(c, lerp(c, float3(0.055, 0.045, 0.035), 0.82), Mask.g * Dirt * (0.45 + 0.75 * Macro.r));
float2 cell = abs(frac(Metres / float2(2.4, 2.3)) - 0.5) * 2.0;
float2 soft = fwidth(Metres) * 1.2 + 0.012;
float seam = max(smoothstep(1.0 - soft.x, 1.0, cell.x), smoothstep(1.0 - soft.y, 1.0, cell.y));
c *= 1.0 - seam * Plates * 0.45;
float amount = Mask.r * (0.62 + 0.62 * Macro.r) + seam * Plates * 0.12;
float edge = 1.04 - Rust * 0.62;
float rust = Rust > 0.01 ? smoothstep(edge - 0.05, edge + 0.05, amount) : 0.0;
float stain = Rust > 0.01 ? smoothstep(edge - 0.45, edge, amount) * 0.45 : 0.0;
c = lerp(c, c * 0.5 + float3(0.085, 0.032, 0.012), stain);
c = lerp(c, lerp(float3(0.050, 0.019, 0.010), float3(0.24, 0.088, 0.032), Mask.b), rust);
float wet = Mask.g * Wet;
c *= 1.0 - 0.55 * wet;
float rough = Rough + (Mask.b - 0.5) * 0.16 + Mask.g * Dirt * 0.18;
rough = lerp(lerp(rough, 0.86, rust), 0.07, wet * 0.95);
return float4(c, rough);
"""
BUMP_CODE = """
float2 dish = (frac(Metres / float2(2.4, 2.3)) - 0.5) * 0.10 * Plates;
return normalize(float3(Normal.xy * Bump + dish, Normal.z));
"""
# Four long waves. The mesh is too coarse for them far out, so they fade with distance.
WAVES = """
float2 p = Pos.xy * 0.01;
float4 wave[5] = { float4(0.94, 0.34, 41.0, 0.46), float4(0.72, -0.69, 27.0, 0.26), float4(0.99, 0.12, 17.0, 0.17),
                   float4(0.42, 0.91, 11.0, 0.09), float4(0.80, 0.60, 7.0, 0.055) };
float fade = saturate(1.0 - (length(p) - 90.0) / 500.0);
float3 offset = 0; float2 slope = 0;
for (int i = 0; i < 5; i++)
{
    float k = 6.28318 / wave[i].z;
    float phase = k * dot(wave[i].xy, p) - sqrt(9.81 * k) * Time;
    offset += float3(-wave[i].xy * sin(phase) * 0.75, cos(phase)) * wave[i].w;
    slope += wave[i].xy * sin(phase) * wave[i].w * k;
}
"""
SEA_COLOR = """
float2 p = Pos.xy * 0.01;
// Distance to the hull at the waterline, for the foam that washes along it
float bow = saturate((p.x - 14.0) / 40.5);
float side = abs(p.y) - 12.6 * pow(max(1.0 - pow(bow, 2.1), 0.0), 0.85);
float away = max(max(side, -p.x - 55.0), p.x - 54.0);
float wash = exp(-max(away, 0.0) / 1.7) * 0.95 + exp(-max(away, 0.0) / 9.0) * 0.28;
float crest = smoothstep(0.42, 0.95, Height) * 0.75;
float far = saturate(length(p) / 1500.0);
float foam = saturate((FoamA * 0.6 + FoamB * 0.7) * 1.25 - (1.0 - saturate(wash + crest * (1.0 - far)))) * 1.5;
foam = saturate(foam);
float3 water = lerp(float3(0.0022, 0.0135, 0.0195), float3(0.006, 0.050, 0.052), saturate(Height * 0.6 + 0.25));
return float4(lerp(water, float3(0.62, 0.68, 0.70), foam), lerp(lerp(0.07, 0.24, sqrt(far)), 0.62, foam));
"""
SEA_NORMAL = """
float d = length(Pos.xy) * 0.01;
float keep = lerp(1.0, 0.30, saturate(d / 700.0));
float2 ripple = (RippleA.xy * 0.55 + RippleB.xy * 0.45) * 0.55 * keep;
return normalize(float3(Slope.xy + ripple, 1.0));
"""
CLOUD_UV = """
float3 d = -normalize(View);
return d.xy / (max(d.z, 0.0) + 0.16) * 0.085 + float2(0.0006, 0.0002) * Time;
"""
CLOUD_COLOR = """
float3 d = -normalize(View);
float cover = smoothstep(0.40, 0.78, Here.r);
float light = saturate(0.62 + (Here.r - Toward.r) * 2.6 - cover * 0.28);
float veil = smoothstep(0.45, 1.0, Here.g) * 0.38;
float3 lit = lerp(float3(0.30, 0.35, 0.42), float3(1.35, 1.27, 1.16), light) * Bright;
lit *= 1.0 + 0.9 * pow(saturate(dot(d, normalize(Sun))), 12.0);
float amount = saturate(cover * 0.94 + veil) * smoothstep(0.0, 0.13, d.z);
return lerp(Sky, lit, amount);
"""


def add(material, kind, x, y, **values):
    result = nodes.create_material_expression(material, getattr(unreal, "MaterialExpression" + kind), x, y)
    for key, value in values.items():
        result.set_editor_property(key, value)
    return result


def wire(source, target, name="", output=""):
    if not nodes.connect_material_expressions(source, output, target, name):
        raise RuntimeError(f"{source.get_name()} does not fit {target.get_name()} {name}")


def code(material, text, size, x, y, **inputs):
    """A piece of shader code. Each input is an expression, or (expression, output name)."""
    result = add(material, "Custom", x, y, code=text.strip(),
                 output_type=getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{size}"))
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    result.set_editor_property("inputs", pins)
    for name, source in inputs.items():
        expression, output = source if isinstance(source, tuple) else (source, "")
        wire(expression, result, name, output)
    return result


def split(material, source, channels, x, y):
    result = add(material, "ComponentMask", x, y, **{c: c in channels for c in "rgba"})
    wire(source, result)
    return result


def fresh(name, folder=FOLDER):
    """An empty material. One that exists is emptied, so everything that uses it keeps it."""
    path = f"{folder}/{name}"
    if assets.does_asset_exist(path):
        material = unreal.load_asset(path)
        nodes.delete_all_material_expressions(material)
        return material
    return tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())


def done(material):
    nodes.layout_material_expressions(material)
    nodes.recompile_material(material)
    assets.save_loaded_asset(material)
    return material


def instance(name, folder, parent):
    path = f"{folder}/{name}"
    item = unreal.load_asset(path) if assets.does_asset_exist(path) else tools.create_asset(
        name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    nodes.set_material_instance_parent(item, parent)
    return item


def finish_instance(item):
    nodes.update_material_instance(item)
    assets.save_loaded_asset(item)
    return item


TEXTURE_CACHE = {}


def import_textures(import_file):
    if TEXTURE_CACHE:
        return TEXTURE_CACHE
    found = TEXTURE_CACHE
    for path in sorted(glob.glob(os.path.join(HERE, "..", "Textures", "T_*.png"))):
        texture = import_file(path, f"{FOLDER}/Textures")
        normal = texture.get_name().endswith("_N")
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if normal
                                    else unreal.TextureCompressionSettings.TC_MASKS)
        assets.save_loaded_asset(texture)
        found[texture.get_name()] = texture
    return found


def sampler(material, kind, texture, uv, x, y, **values):
    normal = texture.get_name().endswith("_N")
    result = add(material, kind, x, y, texture=texture, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
                 if normal else unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, **values)
    wire(uv, result, "UVs")
    return result


def make_surface(textures):
    m = fresh("M_Ship")
    value = {name: add(m, "ScalarParameter", -1400, 100 * i, parameter_name=name, default_value=default)
             for i, (name, default) in enumerate(DEFAULTS.items())}
    paint = add(m, "VectorParameter", -1400, -200, parameter_name="Paint", default_value=unreal.LinearColor(0.3, 0.3, 0.3))
    metres = add(m, "TextureCoordinate", -1800, 0)
    # Shifts the texture for every placed piece
    place = add(m, "ObjectPositionWS", -2000, 300)
    small = add(m, "Multiply", -1850, 300, const_b=0.00137)
    wire(place, small, "A")
    rand = add(m, "Frac", -1750, 300)
    wire(small, rand)
    uv = code(m, "return Metres / Tile + Rand.xy;", 2, -1200, 0, Metres=metres, Tile=value["Tile"], Rand=rand)
    wide = code(m, "return Metres / Tile * 0.137 + Rand.yx;", 2, -1200, 200, Metres=metres, Tile=value["Tile"], Rand=rand)
    mask = sampler(m, "TextureSampleParameter2D", textures["T_Paint_M"], uv, -1000, 0, parameter_name="Mask")
    macro = sampler(m, "TextureSampleParameter2D", textures["T_Paint_M"], wide, -1000, 250, parameter_name="Macro")
    bump = sampler(m, "TextureSampleParameter2D", textures["T_Paint_N"], uv, -1000, 500, parameter_name="Normal")
    look = code(m, SURFACE_CODE, 4, -600, 0, Mask=mask, Macro=macro, Paint=paint, Rand=rand, Metres=metres,
                **{name: value[name] for name in ("Rust", "Dirt", "Wet", "Vary", "Rough", "Plates")})
    normal = code(m, BUMP_CODE, 3, -600, 500, Normal=bump, Metres=metres, Bump=value["Bump"], Plates=value["Plates"])
    nodes.connect_material_property(split(m, look, "rgb", -300, 0), "", Out.MP_BASE_COLOR)
    nodes.connect_material_property(split(m, look, "a", -300, 150), "", Out.MP_ROUGHNESS)
    nodes.connect_material_property(value["Metal"], "", Out.MP_METALLIC)
    nodes.connect_material_property(value["Spec"], "", Out.MP_SPECULAR)
    nodes.connect_material_property(normal, "", Out.MP_NORMAL)
    return done(m)


def make_instances(parent, textures):
    palette = {}
    for surface, (color, changes) in SURFACES.items():
        item = instance(f"MI_Ship_{surface}", FOLDER, parent)
        nodes.set_material_instance_vector_parameter_value(item, "Paint", unreal.LinearColor(*color))
        for key, number in {**DEFAULTS, **changes}.items():
            nodes.set_material_instance_scalar_parameter_value(item, key, number)
        family = TEXTURES.get(surface, "T_Paint")
        nodes.set_material_instance_texture_parameter_value(item, "Mask", textures[f"{family}_M"])
        nodes.set_material_instance_texture_parameter_value(item, "Normal", textures[f"{family}_N"])
        palette[f"M_M03_{surface}"] = finish_instance(item)
    return palette


def make_sea(textures):
    m = fresh("M_Sea")
    m.set_editor_property("tangent_space_normal", False)
    world = add(m, "WorldPosition", -2000, 0,
                world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    # The sea sits at the world origin, so its own space is the world's, in small numbers
    pos = add(m, "TransformPosition", -1800, 0,
              transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
              transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    wire(world, pos)
    time = add(m, "Time", -1800, 200)
    move = code(m, WAVES + "return offset * fade * 100.0;", 3, -1400, 0, Pos=pos, Time=time)
    nodes.connect_material_property(move, "", Out.MP_WORLD_POSITION_OFFSET)
    slope = code(m, WAVES + "return float3(slope * fade, offset.z * fade);", 3, -1400, 200, Pos=pos, Time=time)
    height = split(m, slope, "b", -1200, 300)

    def layer(texture, size, x, y, row):
        uv = code(m, f"return Pos.xy * 0.01 / {size:.2f} + float2({x}, {y}) * Time;", 2, -1400, row, Pos=pos, Time=time)
        return sampler(m, "TextureSample", textures[texture], uv, -1200, row)

    color = code(m, SEA_COLOR, 4, -700, 0, Pos=pos, Height=height,
                 FoamA=(layer("T_Sky_M", 23.0, 0.004, 0.002, 500), "B"), FoamB=(layer("T_Sky_M", 9.0, -0.006, 0.007, 750), "B"))
    normal = code(m, SEA_NORMAL, 3, -700, 400, Pos=pos, Slope=slope,
                  RippleA=layer("T_Water_N", 13.0, 0.028, 0.012, 1000), RippleB=layer("T_Water_N", 5.3, -0.031, 0.045, 1250))
    nodes.connect_material_property(split(m, color, "rgb", -400, 0), "", Out.MP_BASE_COLOR)
    nodes.connect_material_property(split(m, color, "a", -400, 150), "", Out.MP_ROUGHNESS)
    nodes.connect_material_property(add(m, "Constant", -400, 300, r=0.32), "", Out.MP_SPECULAR)
    nodes.connect_material_property(normal, "", Out.MP_NORMAL)
    return done(m)


def make_sky(textures):
    m = fresh("M_Sky")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("is_sky", True)
    view = add(m, "CameraVectorWS", -1600, 0)
    time = add(m, "Time", -1600, 200)
    sun = add(m, "SkyAtmosphereLightDirection", -1600, 400)
    here = code(m, CLOUD_UV, 2, -1300, 0, View=view, Time=time)
    toward = code(m, "return Here + normalize(Sun.xy) * 0.012;", 2, -1100, 200, Here=here, Sun=sun)
    air = add(m, "Add", -900, 500)
    wire(add(m, "SkyAtmosphereViewLuminance", -1100, 450), air, "A")
    wire(add(m, "SkyAtmosphereLightDiskLuminance", -1100, 600), air, "B")
    color = code(m, CLOUD_COLOR, 3, -500, 0, View=view, Sun=sun, Sky=air,
                 Here=sampler(m, "TextureSample", textures["T_Sky_M"], here, -900, 0),
                 Toward=sampler(m, "TextureSample", textures["T_Sky_M"], toward, -900, 250),
                 Bright=add(m, "ScalarParameter", -900, 750, parameter_name="Bright", default_value=1.0))
    nodes.connect_material_property(color, "", Out.MP_EMISSIVE_COLOR)
    return done(m)


def make_all(import_file):
    """Returns material slot name: material, for every slot of the ship's meshes."""
    textures = import_textures(import_file)
    palette = make_instances(make_surface(textures), textures)
    palette["M_M03_Sea"] = make_sea(textures)
    palette["M_M03_Sky"] = make_sky(textures)
    return palette
