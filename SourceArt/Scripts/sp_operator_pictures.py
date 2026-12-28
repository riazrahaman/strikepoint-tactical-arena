"""Strikepoint: photographs the operators for the home screen, each skin on a clear background.

  python sp_operator_pictures.py <output folder> [height] [samples] [operator[:skin] ...]     needs Operators.blend
Also the quickest way to look at them while changing the models: add --turn 150 to see the back, --near for the head,
--rest for the pose they are built in. --hero makes the T_Hero_ pictures at the place and size of the home screen's figure.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sp_operator_list import CARRIES, OPERATORS, SKINS  # noqa: E402

TEXTURES = os.path.join(HERE, "..", "Textures", "Operators")
PLAIN = {   # colour, roughness, metal
    "Glove": ((0.035, 0.034, 0.032), 0.75, 0), "Strap": ((0.045, 0.043, 0.038), 0.8, 0), "Plastic": ((0.022, 0.022, 0.023), 0.48, 0),
    "Metal": ((0.20, 0.20, 0.20), 0.35, 1), "Lens": ((0.012, 0.016, 0.020), 0.06, 0.3), "Shell": ((0.35, 0.02, 0.015), 0.45, 0),
    "Brass": ((0.60, 0.42, 0.16), 0.3, 1), "White": ((0.62, 0.62, 0.60), 0.8, 0), "Red": ((0.012, 0.16, 0.055), 0.75, 0),
}


class Shader:
    def __init__(self, material):
        material.use_nodes = True
        self.tree = material.node_tree
        self.tree.nodes.clear()
        self.out = self.node("ShaderNodeOutputMaterial")
        self.skin = self.node("ShaderNodeBsdfPrincipled")
        self.link(self.skin.outputs[0], self.out.inputs[0])

    def node(self, kind, **values):
        made = self.tree.nodes.new(kind)
        for name, value in values.items():
            setattr(made, name, value)
        return made

    def link(self, a, b):
        self.tree.links.new(a, b)

    def picture(self, name, scale=1.0, color=True):
        image = bpy.data.images.load(os.path.join(TEXTURES, f"{name}.png"), check_existing=True)
        image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        node = self.node("ShaderNodeTexImage", image=image)
        place, spread = self.node("ShaderNodeUVMap"), self.node("ShaderNodeVectorMath", operation="SCALE")
        spread.inputs["Scale"].default_value = scale
        self.link(place.outputs[0], spread.inputs[0])
        self.link(spread.outputs[0], node.inputs[0])
        return node

    def mix(self, mode, share, a, b):
        node = self.node("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        for socket, value in ((node.inputs[0], share), (node.inputs[6], a), (node.inputs[7], b)):
            if hasattr(value, "links"):
                self.link(value, socket)
            else:
                socket.default_value = value
        return node.outputs[2]

    def bumps(self, height, strength, reach):
        node = self.node("ShaderNodeBump")
        node.inputs["Strength"].default_value = strength
        node.inputs["Distance"].default_value = reach
        self.link(height, node.inputs["Height"])
        self.link(node.outputs[0], self.skin.inputs["Normal"])

    def folds(self, name, seams):
        """Baked folds, with green pointing down, and seams on top of them."""
        apart, up, flip = self.node("ShaderNodeSeparateColor"), self.node("ShaderNodeCombineColor"), self.node("ShaderNodeMath", operation="SUBTRACT")
        self.link(self.picture(name, color=False).outputs[0], apart.inputs[0])
        flip.inputs[0].default_value = 1
        self.link(apart.outputs[1], flip.inputs[1])
        for i, socket in enumerate((apart.outputs[0], flip.outputs[0], apart.outputs[2])):
            self.link(socket, up.inputs[i])
        turned = self.node("ShaderNodeNormalMap")
        self.link(up.outputs[0], turned.inputs["Color"])
        self.bumps(seams, 0.5, 0.004)
        bump = self.skin.inputs["Normal"].links[0].from_node
        self.link(turned.outputs[0], bump.inputs["Normal"])

    def set(self, **values):
        for name, value in values.items():
            self.skin.inputs[name.replace("_", " ")].default_value = value


def paint(name, skin):
    look, (_, shirt, trousers, gear, hard) = OPERATORS[name], SKINS[name][skin]
    for slot in bpy.data.objects[f"SK_{name}"].material_slots:
        kind = slot.name.split("_")[-1].split(".")[0]
        material = slot.material = bpy.data.materials.new(f"{name}_{skin}_MI_Op_{kind}")
        shader = Shader(material)
        base = shader.skin.inputs["Base Color"]
        if kind in PLAIN:
            color, rough, metal = PLAIN[kind]
            shader.set(Base_Color=(*color, 1), Roughness=rough, Metallic=metal)
        elif kind == "Skin":
            photo = shader.picture(f"T_{name}_Skin_D")
            shader.link(photo.outputs[0], base)
            shader.bumps(photo.outputs[0], 0.25, 0.002)
            shader.set(Roughness=0.46, Subsurface_Weight=0.12, Subsurface_Scale=0.01)
        elif kind == "Eyes":
            photo = shader.picture(f"T_Eyes_{look['eyes'].title()}_D")
            shader.link(photo.outputs[0], base)
            shader.link(photo.outputs[1], shader.skin.inputs["Alpha"])
            shader.set(Roughness=0.08)
        elif kind in ("Hair", "BrowsM", "BrowsF", "Lashes"):
            photo = shader.picture(f"T_{kind}_D")
            color = [c * (1.0 if kind == "Hair" else 0.5) for c in look["hair_color"]]
            bright = shader.mix("MULTIPLY", 1.0, photo.outputs[0], (*[min(c ** 1.5 * 1.6, 1) for c in color], 1))
            shader.link(bright, base)
            shader.link(photo.outputs[1], shader.skin.inputs["Alpha"])
            shader.set(Roughness=0.42)
        elif kind == "Boots":
            shader.link(shader.mix("MULTIPLY", 1.0, shader.picture("T_Boots_D").outputs[0], (0.16, 0.115, 0.075, 1) if gear in ("Coyote", "Tan") else (0.05, 0.046, 0.042, 1)), base)
            shader.set(Roughness=0.7)
        elif kind == "Uniform":
            mask = shader.node("ShaderNodeSeparateColor")
            folds = shader.picture("T_Uniform_M", color=False)
            shader.link(folds.outputs[0], mask.inputs[0])
            top, low = (shader.picture(f"T_Cloth_{c}_D", 3.0).outputs[0] for c in (shirt, trousers))
            cloth = shader.mix("MIX", mask.outputs[1], top, low)
            twice = shader.node("ShaderNodeVectorMath", operation="SCALE")
            twice.inputs["Scale"].default_value = 2.0
            gray = shader.node("ShaderNodeCombineColor")
            for i in range(3):
                shader.link(mask.outputs[0], gray.inputs[i])
            shader.link(gray.outputs[0], twice.inputs[0])
            shader.link(shader.mix("MULTIPLY", 1.0, cloth, twice.outputs[0]), base)
            shader.folds(f"T_{name}_Uniform_N", mask.outputs[0])
            shader.set(Roughness=0.86, Sheen_Weight=0.15)
        else:                                           # Gear, Hard, Scarf
            cloth = shader.picture(f"T_Cloth_{ {'Gear': gear, 'Hard': hard, 'Scarf': gear, 'Trousers': trousers, 'Webbing': gear}[kind]}_D", {"Hard": 1.6, "Trousers": 1.4}.get(kind, 1.0))
            shader.link(shader.mix("MULTIPLY", 1.0 if kind == "Webbing" else 0.0, cloth.outputs[0], (0.6, 0.6, 0.6, 1)), base)
            if kind == "Gear":
                shader.folds("T_Gear_N", cloth.outputs[0])
            else:
                shader.bumps(cloth.outputs[0], 0.35, 0.002)
            shader.set(Roughness=0.62 if kind == "Hard" else 0.88)


def swing(rig, name, rotation):
    """Turns a bone where it is, by a rotation given in the scene."""
    bpy.context.view_layer.update()
    bone = rig.pose.bones[name]
    spot = Matrix.Translation(bone.matrix.translation)
    bone.matrix = spot @ rotation.to_matrix().to_4x4() @ spot.inverted() @ bone.matrix


def place(rig, name):
    bpy.context.view_layer.update()
    return rig.pose.bones[name].matrix.translation.copy()


def reach(rig, side, wrist, elbow_way):
    """Bends an arm so that the wrist lands on a point, with the elbow towards elbow_way."""
    names = [f"{part}_{side}" for part in ("upperarm", "lowerarm", "hand")]
    a, b, c = (place(rig, n) for n in names)
    upper, lower = (b - a).length, (c - b).length
    line = wrist - a
    far = min(line.length, (upper + lower) * 0.995)
    line.normalize()
    along = (upper ** 2 - lower ** 2 + far ** 2) / (2 * far)
    out = (elbow_way - line * elbow_way.dot(line)).normalized()
    elbow = a + line * along + out * math.sqrt(max(upper ** 2 - along ** 2, 0))
    swing(rig, names[0], (b - a).rotation_difference(elbow - a))
    b, c = place(rig, names[1]), place(rig, names[2])
    swing(rig, names[1], (c - b).rotation_difference(wrist - b))


def aim_hand(rig, side, fingers, palm):
    """Points the fingers one way and the palm another."""
    def frame(way, face):
        way = way.normalized()
        face = (face - way * face.dot(way)).normalized()
        return Matrix((way, face, way.cross(face))).transposed()
    wrist, middle, index, pinky = (place(rig, f"{n}_{side}") for n in ("hand", "middle_01", "index_01", "pinky_01"))
    now = (middle - wrist).cross(index - pinky) * (1 if side == "l" else -1)
    swing(rig, f"hand_{side}", (frame(fingers, palm) @ frame(middle - wrist, now).transposed()).to_quaternion())


def curl(rig, side, amounts):
    for finger, angles in amounts.items():
        index, pinky = place(rig, f"index_01_{side}"), place(rig, f"pinky_01_{side}")
        axis = (index - pinky).normalized() * (-1 if side == "l" else 1)
        for number, angle in enumerate(angles, 1):
            swing(rig, f"{finger}_0{number}_{side}", Quaternion(axis, math.radians(angle)))


def carry(rig, gun, shoulders):
    """Standing at ease with the weapon low across the body."""
    forward = Vector((0.62, -0.52, -0.58)).normalized()          # where the muzzle points
    left = Vector((0, 0, 1)).cross(forward).normalized()
    tilt = Quaternion(forward, math.radians(-12))
    left = tilt @ left
    turned = Matrix((forward, left, forward.cross(left))).transposed()
    grip = Vector((-0.135, -0.315, 1.135))
    gun.matrix_world = Matrix.Translation(grip) @ turned.to_4x4()
    swing(rig, "thigh_l", Quaternion((0, 1, 0), math.radians(-3)))
    swing(rig, "thigh_r", Quaternion((0, 1, 0), math.radians(3)))
    swing(rig, "head", Quaternion((0, 0, 1), math.radians(-7)))
    for side in "lr":
        swing(rig, f"clavicle_{side}", Quaternion((0, 0, 1), math.radians(-6 if side == "l" else 6)))
        bpy.context.view_layer.update()                 # the skeleton is a broad man's
        arm, root = rig.pose.bones[f"upperarm_{side}"], place(rig, f"clavicle_{side}")
        arm.matrix = Matrix.Translation((root - arm.matrix.translation) * (1 - shoulders)) @ arm.matrix
    down = -(turned @ Vector((0, 0, 1)))
    at = lambda x, y, z: grip + turned @ Vector((x, y, z))
    reach(rig, "r", at(-0.075, -0.030, -0.030), Vector((-1.0, 0.55, -0.75)))
    aim_hand(rig, "r", forward * 0.80 + down * 0.60, left)
    curl(rig, "r", {"index": (18, 22, 10), "middle": (52, 75, 35), "ring": (55, 78, 35), "pinky": (58, 78, 35)})
    support = rig_socket(gun, "LeftHandIK")
    reach(rig, "l", support + turned @ Vector((-0.075, 0.045, -0.050)), Vector((1.0, 0.35, -0.8)))
    aim_hand(rig, "l", forward * 0.86 - left * 0.45 - down * 0.10, -down - left * 0.35)
    curl(rig, "l", {"index": (38, 40, 20), "middle": (42, 44, 22), "ring": (44, 46, 22), "pinky": (46, 46, 22)})


def rig_socket(gun, name):
    return gun.matrix_world @ next(o for o in gun.children if o.name.startswith(f"SOCKET_{name}")).matrix_local.translation


def fetch_gun(name):
    with bpy.data.libraries.load(os.path.join(HERE, "..", "Weapons", "Weapons.blend")) as (there, here):
        here.collections = [c for c in there.collections if c == f"SK_{name}"]
    collection = here.collections[0]
    bpy.context.scene.collection.children.link(collection)
    gun = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(gun)
    for obj in collection.objects:
        obj.parent = gun
        for slot in obj.material_slots:
            plain_gun(slot)
    return collection, gun


def plain_gun(slot):
    kind = slot.name.split(".")[0]
    tone = next((t for word, t in GUN.items() if word in kind), ((0.020, 0.020, 0.021), 0.42, 0.75))
    material = slot.material = bpy.data.materials.new(f"Gun_{kind}")
    Shader(material).set(Base_Color=(*tone[0], 1), Roughness=tone[1], Metallic=tone[2])


GUN = {"Tan": ((0.20, 0.145, 0.085), 0.55, 0.1), "Poly": ((0.018, 0.018, 0.019), 0.55, 0), "Green": ((0.050, 0.055, 0.028), 0.6, 0), "Shell": ((0.35, 0.02, 0.015), 0.45, 0), "Rubber": ((0.012, 0.012, 0.012), 0.8, 0),
       "Glass": ((0.01, 0.012, 0.02), 0.05, 0.2), "Lens": ((0.01, 0.012, 0.02), 0.05, 0.2), "Brass": ((0.60, 0.42, 0.16), 0.3, 1)}


def lights():
    for place, size, power, color in (((-2.2, -3.0, 3.2), 1.6, 190, (1.0, 0.86, 0.70)), ((2.8, -1.6, 2.0), 2.4, 55, (0.70, 0.84, 1.0)),
                                      ((1.8, 2.8, 2.8), 1.2, 260, (1.0, 0.72, 0.48)), ((-2.6, 2.2, 2.2), 1.2, 150, (0.62, 0.80, 1.0))):
        lamp = bpy.data.lights.new("Lamp", "AREA")
        lamp.size, lamp.energy, lamp.color = size, power, color
        obj = bpy.data.objects.new("Lamp", lamp)
        obj.location = place
        obj.rotation_euler = (Vector((0, 0, 1.1)) - Vector(place)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(obj)
    world = bpy.context.scene.world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.52, 0.66, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.35


def main():
    words = sys.argv[1:]
    angle = float(words.pop(words.index("--turn") + 1)) if "--turn" in words else 0
    near, rest, hero = "--near" in words, "--rest" in words, "--hero" in words
    words = [w for w in words if not w.startswith("--")]
    out, height, samples = words[0], int((words + [0, 1400])[1] if len(words) > 1 else 1400), int(words[2] if len(words) > 2 else 96)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "..", "Operators", "Operators.blend"))
    scene = bpy.context.scene
    lights()
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = samples, True
    scene.cycles.max_bounces = 5
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.film_transparent = True
    scene.render.resolution_y, scene.render.resolution_x = height, height if near else round(height * 0.56)
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.lens, camera.data.sensor_fit, camera.data.sensor_height = 85, "VERTICAL", 24
    aim, far = (Vector((0, 0, 1.62)), 1.9) if near else (Vector((0, 0, 1.0)), 7.9)
    if hero:                                            # 560 x 640 of the sheet's pixels, 455 of them to a metre
        scene.render.resolution_x, scene.render.resolution_y = round(height * 0.875), height
        aim, far = Vector((0.03, 0, 1.192)), 640 / 455 * 85 / 24
    camera.location = aim + Vector((math.sin(math.radians(angle)) * far, -math.cos(math.radians(angle)) * far, 0.05))
    camera.rotation_euler = (aim - camera.location).to_track_quat("-Z", "Y").to_euler()
    os.makedirs(out, exist_ok=True)
    guns = {}
    if not rest:
        for name in OPERATORS:
            if not words[3:] or any(w.split(":")[0] == name for w in words[3:]):
                guns[name] = fetch_gun(CARRIES[name])
    for name in OPERATORS:
        obj = bpy.data.objects.get(f"SK_{name}")
        picked = [w for w in words[3:] if w.split(":")[0] == name]
        if not obj or (words[3:] and not picked):
            continue
        for other in OPERATORS:
            if f"SK_{other}" in bpy.data.objects:
                bpy.data.objects[f"SK_{other}"].hide_render = other != name
        if guns:
            rig = bpy.data.objects["Armature"]
            for bone in rig.pose.bones:
                bone.matrix_basis = Matrix()
            carry(rig, guns[name][1], 0.82 if OPERATORS[name]["gender"] == "female" else 0.92)
            for other, (collection, _) in guns.items():
                collection.hide_render = other != name
        for skin in range(len(SKINS[name])):
            if picked and not any(w == name or w == f"{name}:{skin}" for w in picked):
                continue
            paint(name, skin)
            scene.render.filepath = os.path.join(os.path.abspath(out), f"{'T_Hero_' if hero else ''}{name}_{skin}.png")
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
