"""Strikepoint: the gun finishes. Used by sp_import_art.py inside the Unreal Editor.

M_Gun wears through to bare metal on the edges that the vertex colour marks (red) and darkens
tight corners (green). It shares its textures with the ship, so run after sp_ship_materials.
"""
import unreal

import sp_ship_materials as kit

FOLDER = "/Game/Strikepoint/Materials/Guns"
Out = unreal.MaterialProperty

# Linear colour, colour under the finish, roughness, metallic, surface grain, how much wear
FINISHES = {
    "MI_GunMetal": ((0.030, 0.031, 0.033), (0.30, 0.29, 0.27), 0.38, 0.75, 0.12, 0.8),
    "MI_GunPolymer": ((0.018, 0.019, 0.020), (0.055, 0.055, 0.053), 0.58, 0.0, 0.50, 0.7),
    "MI_GunRubber": ((0.011, 0.011, 0.011), (0.03, 0.03, 0.03), 0.80, 0.0, 0.40, 0.4),
    "MI_GunTan": ((0.215, 0.150, 0.080), (0.33, 0.27, 0.19), 0.55, 0.0, 0.35, 0.6),
    "MI_GunGreen": ((0.075, 0.080, 0.036), (0.17, 0.17, 0.12), 0.55, 0.0, 0.35, 0.6),
    "MI_GunShell": ((0.45, 0.020, 0.015), (0.50, 0.08, 0.06), 0.45, 0.0, 0.10, 0.4),
    "MI_GunBrass": ((0.60, 0.38, 0.12), (0.70, 0.48, 0.20), 0.30, 1.0, 0.05, 0.3),
    "MI_GunLens": ((0.010, 0.018, 0.026), (0.010, 0.018, 0.026), 0.04, 0.0, 0.0, 0.0),
}

LOOK = """
float worn = Edge.r * saturate(Patch.b * 2.4 - 0.9) * Wear;
float open = lerp(0.35, 1.0, Edge.g);
return float4(lerp(Paint, Bare, worn) * open, saturate(Rough + (Smudge.b - 0.5) * 0.24 - worn * 0.10));
"""


def make_master(textures):
    m = kit.fresh("M_Gun", FOLDER)
    m.set_editor_property("used_with_skeletal_mesh", True)
    paint = kit.add(m, "VectorParameter", -1200, 0, parameter_name="Paint")
    bare = kit.add(m, "VectorParameter", -1200, 200, parameter_name="Bare")
    number = {name: kit.add(m, "ScalarParameter", -1200, 400 + 100 * i, parameter_name=name)
              for i, name in enumerate(("Rough", "Metal", "Grain", "Wear"))}
    edge = kit.add(m, "VertexColor", -1200, 900)

    def layer(name, tiling, row):
        uv = kit.add(m, "TextureCoordinate", -1000, row, u_tiling=tiling, v_tiling=tiling)
        return kit.sampler(m, "TextureSample", textures[name], uv, -800, row)

    look = kit.code(m, LOOK, 4, -400, 0, Paint=paint, Bare=bare, Edge=edge, Patch=layer("T_Deck_M", 2.0, 0),
                    Smudge=layer("T_Paint_M", 1.3, 250), Rough=number["Rough"], Wear=number["Wear"])
    grain = kit.code(m, "return normalize(float3(Normal.xy * Grain, Normal.z));", 3, -400, 500,
                     Normal=layer("T_Deck_N", 4.0, 500), Grain=number["Grain"])
    kit.nodes.connect_material_property(kit.split(m, look, "rgb", -200, 0), "", Out.MP_BASE_COLOR)
    kit.nodes.connect_material_property(kit.split(m, look, "a", -200, 150), "", Out.MP_ROUGHNESS)
    kit.nodes.connect_material_property(number["Metal"], "", Out.MP_METALLIC)
    kit.nodes.connect_material_property(grain, "", Out.MP_NORMAL)
    return kit.done(m)


def make_all(import_file):
    """Returns material slot name: material."""
    master = make_master(kit.import_textures(import_file))
    palette = {}
    for name, (paint, bare, rough, metal, grain, wear) in FINISHES.items():
        item = kit.instance(name, FOLDER, master)
        for key, color in (("Paint", paint), ("Bare", bare)):
            kit.nodes.set_material_instance_vector_parameter_value(item, key, unreal.LinearColor(*color))
        for key, value in (("Rough", rough), ("Metal", metal), ("Grain", grain), ("Wear", wear)):
            kit.nodes.set_material_instance_scalar_parameter_value(item, key, value)
        palette[name] = kit.finish_instance(item)
    return palette
