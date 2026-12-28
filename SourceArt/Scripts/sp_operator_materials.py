"""Strikepoint: skin, cloth and gear materials of the operators. Used by sp_import_art.py inside the Unreal Editor.

A skin of an operator only swaps materials, so all of them share one body. Materials that look the same are made once.
"""
import glob
import os

import unreal

import sp_ship_materials as kit
from sp_operator_list import OPERATORS, SKINS

FOLDER = "/Game/Strikepoint/Materials/Operators"
SOURCE = os.path.join(kit.HERE, "..", "Textures", "Operators")
Out = unreal.MaterialProperty
Kind = unreal.MaterialSamplerType

# Linear colour, roughness, metallic. Slots that look the same on everyone.
PLAIN = {
    "Glove": ((0.035, 0.034, 0.032), 0.75, 0.0), "Strap": ((0.045, 0.043, 0.038), 0.80, 0.0), "Plastic": ((0.022, 0.022, 0.023), 0.48, 0.0),
    "Metal": ((0.20, 0.20, 0.20), 0.35, 1.0), "Lens": ((0.012, 0.016, 0.020), 0.06, 0.0), "Shell": ((0.35, 0.020, 0.015), 0.45, 0.0),
    "Brass": ((0.60, 0.42, 0.16), 0.30, 1.0), "White": ((0.62, 0.62, 0.60), 0.80, 0.0), "Red": ((0.45, 0.010, 0.012), 0.75, 0.0),
}
# Slot: texture repeats, shade, roughness, weave
CLOTH = {"Gear": (1.0, 1.0, 0.88, 1.0), "Webbing": (1.0, 0.6, 0.90, 0.8), "Scarf": (1.0, 1.0, 0.92, 0.9), "Trousers": (1.4, 1.0, 0.86, 0.6), "Hard": (1.6, 1.0, 0.60, 0.25)}
HAIR = ("Hair", "BrowsM", "BrowsF", "Lashes")

UNIFORM = """
float3 cloth = lerp(Shirt, Trousers, Mask.g);
return float4(cloth * Mask.r * 2.0, 0.90 - 0.10 * Mask.r);
"""
UNIFORM_NORMAL = "return normalize(float3(Folds.xy * 1.2 + Weave.xy * 0.35, Folds.z));"
CLOTH_NORMAL = "return normalize(float3(Weave.xy * Bump, Weave.z));"


def import_textures(import_file):
    found = {}
    for path in sorted(glob.glob(os.path.join(SOURCE, "T_*.png"))):
        texture = import_file(path, f"{FOLDER}/Textures")
        kind = texture.get_name()[-1]
        settings = unreal.TextureCompressionSettings
        texture.set_editor_property("srgb", kind == "D")
        texture.set_editor_property("compression_settings", {"N": settings.TC_NORMALMAP, "M": settings.TC_MASKS}.get(kind, settings.TC_DEFAULT))
        kit.assets.save_loaded_asset(texture)
        found[texture.get_name()] = texture
    return found


def begin(name):
    m = kit.fresh(name, FOLDER)
    m.set_editor_property("used_with_skeletal_mesh", True)
    return m


def picture(m, texture, uv, y, parameter=None):
    """A texture sample, as a parameter if it gets a name."""
    kind = {"N": Kind.SAMPLERTYPE_NORMAL, "M": Kind.SAMPLERTYPE_MASKS}.get(texture.get_name()[-1], Kind.SAMPLERTYPE_COLOR)
    values = {"parameter_name": parameter} if parameter else {}
    node = kit.add(m, "TextureSampleParameter2D" if parameter else "TextureSample", -900, y, texture=texture, sampler_type=kind, **values)
    if uv:
        kit.wire(uv, node, "UVs")
    return node


def repeat(m, times, y):
    return kit.add(m, "TextureCoordinate", -1200, y, u_tiling=times, v_tiling=times)


def number(m, name, value, y):
    return kit.add(m, "ScalarParameter", -900, y, parameter_name=name, default_value=value)


def color(m, name, y):
    return kit.add(m, "VectorParameter", -900, y, parameter_name=name, default_value=unreal.LinearColor(1, 1, 1))


def plug(source, target, output=""):
    kit.nodes.connect_material_property(source, output, target)


def make_uniform(t):
    m = begin("M_OpUniform")
    cloth = repeat(m, 3.0, 0)
    look = kit.code(m, UNIFORM, 4, -500, 0, Shirt=(picture(m, t["T_Cloth_Olive_D"], cloth, 0, "Shirt"), "RGB"),
                    Trousers=(picture(m, t["T_Cloth_Olive_D"], cloth, 250, "Trousers"), "RGB"), Mask=picture(m, t["T_Uniform_M"], None, 500))
    normal = kit.code(m, UNIFORM_NORMAL, 3, -500, 500, Folds=picture(m, t["T_OP01_Assault_Uniform_N"], None, 750, "Folds"), Weave=picture(m, t["T_Cloth_N"], cloth, 1000))
    plug(kit.split(m, look, "rgb", -250, 0), Out.MP_BASE_COLOR)
    plug(kit.split(m, look, "a", -250, 150), Out.MP_ROUGHNESS)
    plug(kit.add(m, "Constant", -250, 300, r=0.25), Out.MP_SPECULAR)
    plug(normal, Out.MP_NORMAL)
    return kit.done(m)


def make_cloth(t):
    m = begin("M_OpCloth")
    uv = kit.code(m, "return UV * Repeats;", 2, -1200, 0, UV=kit.add(m, "TextureCoordinate", -1400, 0), Repeats=number(m, "Repeats", 1.0, -200))
    look = kit.code(m, "return Cloth * Tint;", 3, -500, 0, Cloth=(picture(m, t["T_Cloth_Olive_D"], uv, 0, "Cloth"), "RGB"), Tint=color(m, "Tint", 250))
    normal = kit.code(m, CLOTH_NORMAL, 3, -500, 500, Weave=picture(m, t["T_Cloth_N"], uv, 500, "Weave"), Bump=number(m, "Bump", 0.8, 750))
    plug(look, Out.MP_BASE_COLOR)
    plug(number(m, "Rough", 0.88, 850), Out.MP_ROUGHNESS)
    plug(kit.add(m, "Constant", -250, 300, r=0.3), Out.MP_SPECULAR)
    plug(normal, Out.MP_NORMAL)
    return kit.done(m)


def make_plain():
    m = begin("M_OpPlain")
    plug(color(m, "Tint", 0), Out.MP_BASE_COLOR)
    plug(number(m, "Rough", 0.5, 250), Out.MP_ROUGHNESS)
    plug(number(m, "Metal", 0.0, 350), Out.MP_METALLIC)
    return kit.done(m)


def make_photo(name, texture, rough, masked):
    """Skin and eyes. The clear front of the eye is cut away."""
    m = begin(name)
    photo = picture(m, texture, None, 0, "Photo")
    plug(photo, Out.MP_BASE_COLOR, "RGB")
    plug(kit.add(m, "Constant", -500, 250, r=rough), Out.MP_ROUGHNESS)
    plug(kit.add(m, "Constant", -500, 350, r=0.35), Out.MP_SPECULAR)
    if masked:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        plug(photo, Out.MP_OPACITY_MASK, "A")
    return kit.done(m)


def make_hair(t):
    m = begin("M_OpHair")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    photo = picture(m, t["T_Hair_D"], None, 0, "Photo")
    plug(kit.code(m, "return Photo * Tint;", 3, -500, 0, Photo=(photo, "RGB"), Tint=color(m, "Tint", 250)), Out.MP_BASE_COLOR)
    plug(photo, Out.MP_OPACITY_MASK, "A")
    plug(kit.add(m, "Constant", -500, 250, r=0.45), Out.MP_ROUGHNESS)
    return kit.done(m)


class Wardrobe:
    """Finds or makes the material for one slot of one operator in one skin."""

    def __init__(self, import_file):
        self.textures = t = import_textures(import_file)
        self.uniform, self.cloth, self.plain, self.hair = make_uniform(t), make_cloth(t), make_plain(), make_hair(t)
        self.skin = make_photo("M_OpSkin", t["T_OP01_Assault_Skin_D"], 0.48, False)
        self.eyes = make_photo("M_OpEyes", t["T_Eyes_Brown_D"], 0.10, True)
        self.made = {}

    def item(self, name, parent, pictures=(), colors=(), numbers=()):
        if name not in self.made:
            item = kit.instance(name, FOLDER, parent)
            for key, texture in dict(pictures).items():
                kit.nodes.set_material_instance_texture_parameter_value(item, key, self.textures[texture])
            for key, value in dict(colors).items():
                kit.nodes.set_material_instance_vector_parameter_value(item, key, unreal.LinearColor(*value))
            for key, value in dict(numbers).items():
                kit.nodes.set_material_instance_scalar_parameter_value(item, key, value)
            self.made[name] = kit.finish_instance(item)
        return self.made[name]

    def get(self, operator, skin, slot):
        look = OPERATORS[operator]
        _, shirt, trousers, gear, hard = SKINS[operator][skin]
        if slot in PLAIN:
            tint, rough, metal = PLAIN[slot]
            return self.item(f"MI_Op_{slot}", self.plain, colors={"Tint": tint}, numbers={"Rough": rough, "Metal": metal})
        if slot == "Skin":
            return self.item(f"MI_Op_Skin_{operator}", self.skin, {"Photo": f"T_{operator}_Skin_D"})
        if slot == "Eyes":
            eyes = look["eyes"].title()
            return self.item(f"MI_Op_Eyes_{eyes}", self.eyes, {"Photo": f"T_Eyes_{eyes}_D"})
        if slot in HAIR:
            tint = [min((c * (1.0 if slot == "Hair" else 0.5)) ** 1.5 * 1.6, 1.0) for c in look["hair_color"]]
            return self.item(f"MI_Op_{slot}_{operator}", self.hair, {"Photo": f"T_{slot}_D"}, {"Tint": tint})
        if slot == "Uniform":
            return self.item(f"MI_Op_Uniform_{operator}_{shirt}_{trousers}", self.uniform, {"Folds": f"T_{operator}_Uniform_N", "Shirt": f"T_Cloth_{shirt}_D", "Trousers": f"T_Cloth_{trousers}_D"})
        if slot == "Boots":
            sand = gear in ("Coyote", "Tan")
            return self.item(f"MI_Op_Boots_{'Sand' if sand else 'Dark'}", self.cloth, {"Cloth": "T_Boots_D"},
                             {"Tint": (0.16, 0.115, 0.075) if sand else (0.05, 0.046, 0.042)}, {"Repeats": 1.0, "Bump": 0.2, "Rough": 0.70})
        color = {"Hard": hard, "Trousers": trousers}.get(slot, gear)
        repeats, shade, rough, bump = CLOTH[slot]
        return self.item(f"MI_Op_{slot}_{color}", self.cloth, {"Cloth": f"T_Cloth_{color}_D", "Weave": "T_Gear_N" if slot == "Gear" else "T_Cloth_N"}, {"Tint": (shade,) * 3},
                         {"Repeats": repeats, "Bump": bump, "Rough": rough})


# Slots that change with the skin
WORN = ("Uniform", "Boots", "Gear", "Webbing", "Scarf", "Trousers", "Hard")
