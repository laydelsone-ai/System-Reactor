"""Render the rigged Blender source into per-frame PNGs from eight directions.

Run inside Blender:
    blender --background --python tools/render_sprites.py
"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.abspath(os.environ.get("CHARACTER_ROOT", "."))
SOURCE_BLEND = os.environ.get("BLEND_SOURCE", os.path.join(ROOT, "build", "personaje.blend"))
FRAME_ROOT = os.path.join(ROOT, "build", "frames")
SIZE = int(os.environ.get("RENDER_SIZE", "128"))
FRAME_COUNT = int(os.environ.get("FRAMES", "8"))
FILTERS = [x.strip().lower() for x in os.environ.get("ANIMS", "idle,walk,jog,sprint,stick").split(",") if x.strip()]
DIRECTIONS = ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]

if FRAME_COUNT < 2:
    sys.exit("FRAMES debe ser al menos 2.")

if not os.path.isfile(SOURCE_BLEND):
    sys.exit(f"No existe el archivo de Blender: {SOURCE_BLEND}")

# Render the editable source scene directly so all authored Actions are available.
bpy.ops.wm.open_mainfile(filepath=SOURCE_BLEND)
scene = bpy.context.scene
arm = next((obj for obj in scene.objects if obj.type == "ARMATURE"), None)
meshes = [obj for obj in scene.objects if obj.type == "MESH"]
if not meshes:
    sys.exit("El proyecto de Blender no contiene mallas.")
if not arm:
    sys.exit("El proyecto de Blender no contiene un armature.")

# Rotate the entire rigged character around the scene origin.
pivot = bpy.data.objects.new("sprite_direction_pivot", None)
scene.collection.objects.link(pivot)
for obj in list(scene.objects):
    if obj.parent is None and obj != pivot and obj.type not in {"CAMERA", "LIGHT"}:
        obj.parent = pivot

actions = []
for action in bpy.data.actions:
    if any(token in action.name.lower() for token in FILTERS):
        actions.append(action)
if not actions:
    sys.exit("No se encontraron acciones. Disponibles: " + ", ".join(a.name for a in bpy.data.actions))

# Keep NLA tracks muted: render only the selected action.
if arm.animation_data:
    for track in arm.animation_data.nla_tracks:
        track.mute = True

arm.animation_data_create()
arm.animation_data.action = actions[0]
scene.frame_set(int(actions[0].frame_range[0]))
depsgraph = bpy.context.evaluated_depsgraph_get()
points = []
for obj in meshes:
    evaluated = obj.evaluated_get(depsgraph)
    points.extend(evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box)
if not points:
    sys.exit("No se pudieron calcular los límites del personaje.")

minimum = min(point.z for point in points)
maximum = max(point.z for point in points)
height = max(0.1, maximum - minimum)
center = Vector((0, 0, (minimum + maximum) * 0.5))

camera_data = bpy.data.cameras.new("sprite_camera")
camera_data.type = "ORTHO"
camera_data.ortho_scale = height * 1.38
camera = bpy.data.objects.new("sprite_camera", camera_data)
scene.collection.objects.link(camera)
camera.location = center + Vector((0, -6.0 * height, 3.45 * height))
camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = camera

for name, energy, rotation in (("sprite_key", 2.2, (38, 0, -32)), ("sprite_fill", 0.8, (55, 0, 145))):
    light_data = bpy.data.lights.new(name, "AREA")
    light_data.energy = energy * 450
    light_data.shape = "DISK"
    light_data.size = 4.0
    light_obj = bpy.data.objects.new(name, light_data)
    scene.collection.objects.link(light_obj)
    light_obj.location = center + Vector((math.sin(math.radians(rotation[2])) * 3.5, -4.0, 4.0))
    light_obj.rotation_euler = (center - light_obj.location).to_track_quat("-Z", "Y").to_euler()

world = bpy.data.worlds.new("sprite_world")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.29, 0.34, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
scene.world = world
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 8
scene.render.film_transparent = True
scene.render.resolution_x = SIZE
scene.render.resolution_y = SIZE
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "Medium High Contrast"
scene.render.image_settings.color_depth = "8"

os.makedirs(FRAME_ROOT, exist_ok=True)
for action in actions:
    arm.animation_data.action = action
    start, end = action.frame_range
    frame_dir = os.path.join(FRAME_ROOT, action.name)
    os.makedirs(frame_dir, exist_ok=True)
    # Cyclic locomotion omits the repeated endpoint; the stick swing includes its recovery pose.
    one_shot = action.name.lower() == "stick_swing"
    denominator = max(1, FRAME_COUNT - 1) if one_shot else FRAME_COUNT
    for row, direction in enumerate(DIRECTIONS):
        pivot.rotation_euler.z = math.radians(45.0 * row)
        for column in range(FRAME_COUNT):
            frame = start + (end - start) * column / denominator
            whole = int(frame)
            scene.frame_set(whole, subframe=frame - whole)
            filename = os.path.join(frame_dir, f"{direction}_{column:03d}.png")
            scene.render.filepath = filename
            bpy.ops.render.render(write_still=True)
    print(f"OK frames: {action.name}", flush=True)

print(f"OK sprite frame source: {FRAME_ROOT}", flush=True)
