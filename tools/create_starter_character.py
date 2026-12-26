"""Create a rigged, low-poly anime-inspired starter character for World Laboratory.
Run: blender --background --python tools/create_starter_character.py
"""
from __future__ import annotations
import math
import os
import bpy
from mathutils import Vector

ROOT = os.path.abspath(os.environ.get("CHARACTER_ROOT", "."))
MODEL_DIR = os.path.join(ROOT, "modelo")
BUILD_DIR = os.path.join(ROOT, "build")
GLB_PATH = os.path.join(MODEL_DIR, "personaje.glb")
BLEND_PATH = os.path.join(BUILD_DIR, "personaje.blend")
os.makedirs(MODEL_DIR, exist_ok=True)
os.makedirs(BUILD_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = scene.render.resolution_y = 256
scene.render.film_transparent = True


def mat(name, color, roughness=0.78):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    return material


M = {
    "skin": mat("Skin - warm ivory", (0.72, 0.49, 0.38)),
    "hair": mat("Hair - silver white", (0.76, 0.83, 0.90), 0.52),
    "hair_shadow": mat("Hair - blue silver shade", (0.35, 0.45, 0.57)),
    "eye": mat("Eyes - crimson", (0.72, 0.018, 0.065), 0.32),
    "eye_dark": mat("Eyes - dark pupil", (0.10, 0.008, 0.02), 0.3),
    "white": mat("Eye highlights", (0.96, 0.94, 0.88), 0.3),
    "tunic": mat("Starter tunic - muted blue", (0.19, 0.32, 0.43)),
    "trim": mat("Tunic trim - linen", (0.68, 0.68, 0.60)),
    "pants": mat("Trousers - charcoal", (0.075, 0.11, 0.16)),
    "leather": mat("Boots and belt - worn brown", (0.25, 0.13, 0.065)),
    "leather_hi": mat("Leather highlights", (0.45, 0.27, 0.12)),
    "wood": mat("Starter stick - natural wood", (0.36, 0.20, 0.085)),
}

# Bones are deliberately simple: enough separation for readable locomotion and a stick pose.
bpy.ops.object.armature_add(location=(0, 0, 0))
RIG = bpy.context.object
RIG.name = "StarterAdventurer_Rig"
RIG.data.name = "StarterAdventurer_Skeleton"
bpy.ops.object.mode_set(mode="EDIT")
edit = RIG.data.edit_bones
edit["Bone"].name = "root"
edit["root"].head, edit["root"].tail = (0, 0, 0), (0, 0, 0.25)
edit["root"].use_deform = False
bones = {
    "pelvis": ((0, 0, .72), (0, 0, .91), "root"),
    "spine": ((0, 0, .88), (0, 0, 1.28), "pelvis"),
    "head": ((0, 0, 1.30), (0, 0, 1.68), "spine"),
    "arm.L": ((-.23, 0, 1.18), (-.42, -.02, .82), "spine"),
    "hand.L": ((-.42, -.02, .82), (-.45, -.04, .72), "arm.L"),
    "arm.R": ((.23, 0, 1.18), (.42, -.02, .82), "spine"),
    "hand.R": ((.42, -.02, .82), (.46, -.04, .72), "arm.R"),
    "leg.L": ((-.11, 0, .76), (-.12, -.02, .16), "pelvis"),
    "leg.R": ((.11, 0, .76), (.12, -.02, .16), "pelvis"),
}
for name, (head, tail, parent) in bones.items():
    bone = edit.new(name)
    bone.head, bone.tail = head, tail
    bone.parent = edit[parent]
bpy.ops.object.mode_set(mode="OBJECT")
RIG.show_in_front = True


def bind(obj, bone_name, material):
    if material:
        obj.data.materials.append(material)
    group = obj.vertex_groups.new(name=bone_name)
    group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    modifier = obj.modifiers.new("Character Rig", "ARMATURE")
    modifier.object = RIG
    obj.parent = RIG
    obj.matrix_parent_inverse = RIG.matrix_world.inverted()
    for polygon in obj.data.polygons:
        polygon.use_smooth = False
    return obj


def ball(name, pos, scale, bone, material, segments=14, rings=10):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    return bind(obj, bone, material)


def rod(name, start, end, radius, bone, material, sides=8):
    a, b = Vector(start), Vector(end)
    axis = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=radius, depth=axis.length, location=(a + b) * .5)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = axis.to_track_quat("Z", "Y")
    return bind(obj, bone, material)


def spike(name, pos, direction, radius, depth, bone, material):
    bpy.ops.mesh.primitive_cone_add(vertices=7, radius1=radius, radius2=.006, depth=depth, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector(direction).to_track_quat("Z", "Y")
    return bind(obj, bone, material)


# Body: plain cloth only, no armor, cape, shield or advanced equipment.
ball("TunicBody", (0, .005, 1.08), (.255, .18, .31), "spine", M["tunic"], 18, 14)
ball("TunicHem", (0, .005, .86), (.26, .185, .12), "pelvis", M["tunic"], 18, 12)
ball("SimpleCollar", (0, -.015, 1.29), (.13, .14, .055), "spine", M["trim"], 12, 8)
# Belt ring and buckle.
bpy.ops.mesh.primitive_torus_add(major_segments=20, minor_segments=6, major_radius=.205, minor_radius=.022, location=(0, 0, .88))
belt = bpy.context.object
belt.name = "SimpleLeatherBelt"
belt.scale.y = .8
bind(belt, "pelvis", M["leather"])
ball("BeltBuckle", (0, -.17, .88), (.04, .018, .04), "pelvis", M["leather_hi"], 10, 8)

for side, sign in (("L", -1), ("R", 1)):
    x = sign * .11
    rod(f"Trouser_{side}", (x, 0, .78), (x * 1.08, -.015, .19), .09, f"leg.{side}", M["pants"], 10)
    ball(f"Boot_{side}", (x * 1.08, -.095, .105), (.09, .17, .09), f"leg.{side}", M["leather"], 12, 8)
    ball(f"BootToe_{side}", (x * 1.08, -.19, .09), (.085, .10, .06), f"leg.{side}", M["leather_hi"], 10, 8)
    rod(f"Sleeve_{side}", (sign * .24, 0, 1.17), (sign * .43, -.02, .82), .085, f"arm.{side}", M["tunic"], 10)
    ball(f"Hand_{side}", (sign * .445, -.03, .755), (.06, .055, .07), f"hand.{side}", M["skin"], 10, 8)

# Head and recognizable silver/red anime-style features.
ball("Face", (0, -.005, 1.58), (.22, .20, .27), "head", M["skin"], 20, 16)
ball("HairCap", (0, .005, 1.765), (.245, .225, .14), "head", M["hair"], 18, 12)
for side, sign in (("L", -1), ("R", 1)):
    spike(f"SideHair_{side}", (sign * .19, .035, 1.60), (sign * .25, .02, -1), .07, .28, "head", M["hair_shadow"])
    ball(f"Eye_{side}", (sign * .09, -.188, 1.60), (.045, .025, .06), "head", M["eye"], 12, 8)
    ball(f"Pupil_{side}", (sign * .09, -.211, 1.60), (.018, .012, .032), "head", M["eye_dark"], 10, 8)
    ball(f"EyeGlint_{side}", (sign * .103, -.222, 1.623), (.009, .006, .012), "head", M["white"], 8, 6)
for i, (x, y, z, direction) in enumerate([
    (-.16, -.15, 1.75, (-.4, -.3, 1)), (-.07, -.19, 1.78, (-.2, -.5, 1)),
    (.03, -.20, 1.78, (.05, -.55, 1)), (.13, -.16, 1.75, (.35, -.3, 1)),
    (-.09, .08, 1.83, (-.3, .2, 1)), (.08, .08, 1.83, (.3, .2, 1)),
]):
    spike(f"HairSpike_{i}", (x, y, z), direction, .067, .22, "head", M["hair"] if i < 4 else M["hair_shadow"])
ball("Nose", (0, -.197, 1.545), (.022, .018, .025), "head", M["skin"], 8, 6)

# Starting weapon: plain wooden stick, permanently parented to the right hand bone.
rod("Starter_Wooden_Stick", (.49, -.035, .68), (.44, -.035, 1.28), .025, "hand.R", M["wood"], 8)
rod("Stick_Grip", (.475, -.038, .79), (.465, -.038, .91), .030, "hand.R", M["leather_hi"], 8)

# Every clip keys every deform bone at each sample, preventing stale poses from leaking between clips.
def make_clip(name, frames, pose_fn, cyclic=True):
    RIG.animation_data_create()
    for track in RIG.animation_data.nla_tracks:
        track.mute = True
    action = bpy.data.actions.new(name)
    RIG.animation_data.action = action
    for frame in frames:
        pose = pose_fn(frame)
        scene.frame_set(int(frame), subframe=frame - int(frame))
        for pb in RIG.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = pose.get(pb.name, (0, 0, 0))
            pb.location = (0, 0, 0)
            pb.keyframe_insert(data_path="rotation_euler", frame=frame, group=pb.name)
            if pb.name == "root":
                pb.location = (0, 0, pose.get("root_z", 0.0))
                pb.keyframe_insert(data_path="location", frame=frame, group="root")
    for curve in action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
        if cyclic:
            curve.modifiers.new(type="CYCLES")
    RIG.animation_data.action = None
    track = RIG.animation_data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, int(frames[0]), action)
    strip.blend_type = "REPLACE"
    strip.extrapolation = "NOTHING"
    track.mute = True
    return action


def idle(f):
    p = math.sin((f - 1) / 32 * math.tau)
    return {"root_z": .012 * p, "spine": (.012 * p, 0, 0)}


def locomotion(scale, bounce, period):
    def pose(f):
        p = math.sin((f - 1) / period * math.tau)
        return {
            "leg.L": (scale * p, 0, 0), "leg.R": (-scale * p, 0, 0),
            "arm.L": (-scale * .7 * p, 0, 0), "arm.R": (scale * .7 * p, 0, 0),
            "root_z": bounce * abs(p), "spine": (scale * .06, 0, 0),
        }
    return pose


def ready(f):
    p = math.sin((f - 1) / 20 * math.tau)
    return {"arm.R": (.18 + .035 * p, 0, .08), "hand.R": (0, 0, 0), "arm.L": (-.05 * p, 0, 0)}


def swing(f):
    if f <= 4:
        t = (f - 1) / 3
        shoulder, elbow = .15 + .9 * t, -.1 - .35 * t
    elif f <= 7:
        t = (f - 4) / 3
        shoulder, elbow = 1.05 - 1.9 * t, -.45 + .8 * t
    else:
        t = (f - 7) / 3
        shoulder, elbow = -.85 + .9 * t, .35 - .4 * t
    return {"arm.R": (shoulder, 0, .12), "hand.R": (0, 0, 0), "arm.L": (-.12, 0, -.04), "root_z": .02 if 4 <= f <= 7 else 0.0}


make_clip("idle", [1, 9, 17, 25, 33], idle)
make_clip("walk", [1, 5, 9, 13, 17], locomotion(.48, .025, 16))
make_clip("jog", [1, 4, 7, 10, 13], locomotion(.68, .05, 12))
make_clip("sprint", [1, 3.5, 6, 8.5, 11], locomotion(.88, .08, 10))
make_clip("stick_ready", [1, 6, 11, 16, 21], ready)
make_clip("stick_swing", [1, 4, 7, 10], swing, cyclic=False)

scene.frame_start, scene.frame_end = 1, 33
scene.frame_set(1)
try:
    import addon_utils
    addon_utils.enable("io_scene_gltf2", default_set=True, persistent=True)
except Exception as exc:
    print(f"WARN glTF add-on: {exc}", flush=True)
for track in RIG.animation_data.nla_tracks:
    track.mute = True
bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
# The glTF exporter exports individual actions/NLA tracks. Unmute only during export.
for track in RIG.animation_data.nla_tracks:
    track.mute = False
RIG.animation_data.action = None
bpy.ops.object.select_all(action="DESELECT")
RIG.select_set(True)
for obj in scene.objects:
    if obj.type == "MESH":
        obj.select_set(True)
bpy.context.view_layer.objects.active = RIG
bpy.ops.export_scene.gltf(
    filepath=GLB_PATH, export_format="GLB", use_selection=True,
    export_animations=True, export_animation_mode="ACTIONS",
    export_nla_strips=True, export_skins=True,
)
if not os.path.isfile(GLB_PATH) or os.path.getsize(GLB_PATH) < 1024:
    raise RuntimeError("GLB no creado o demasiado pequeño.")
print(f"OK GLB: {GLB_PATH} ({os.path.getsize(GLB_PATH)} bytes)", flush=True)
print(f"OK BLEND: {BLEND_PATH}", flush=True)
