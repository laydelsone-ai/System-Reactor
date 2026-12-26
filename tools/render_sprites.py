#!/usr/bin/env python3
"""Renderiza un GLB humanoide riggeado a sprites pixel-art para Godot 4."""
from __future__ import annotations
import json, math, os, re, sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import bpy
from mathutils import Vector
from PIL import Image, ImageFilter

MODELO = Path(os.environ.get("MODELO", "modelo/personaje.glb"))
SALIDA = Path(os.environ.get("SALIDA", "assets/sprites/player"))
PIXEL = int(os.environ.get("PIXEL", "96"))
COLORES = int(os.environ.get("COLORES", "32"))
PALO = os.environ.get("PALO", "1").strip().lower() in {"1", "true", "yes", "si"}
FRAMES = int(os.environ.get("FRAMES", "8"))
FPS = float(os.environ.get("FPS", "10"))
TAM = PIXEL * 4
GODOT_PREFIX = os.environ.get("GODOT_RESOURCE_PREFIX", "res://assets/sprites/player/")
DIRECTIONS = ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]
DIRECTION_OFFSET = int(os.environ.get("DIRECTION_OFFSET", "0")) % 8
ANIM_FILTERS = [x.strip().lower() for x in os.environ.get(
    "ANIMS", "idle,walk,walk_back,strafe_left,strafe_right,run,sprint,jump,slash,hit,death"
).split(",") if x.strip()]
OUTLINE = tuple(int(x) for x in os.environ.get("OUTLINE_RGB", "18,16,24").split(","))
ALIASES = {
    "idle": ("idle", "stand"), "walk": ("walk",),
    "walk_back": ("walkback", "backwardwalk", "walkbackward"),
    "strafe_left": ("strafeleft", "leftstrafe", "walkleft"),
    "strafe_right": ("straferight", "rightstrafe", "walkright"),
    "run": ("run",), "sprint": ("sprint",), "jump": ("jump",),
    "slash": ("slash", "sword", "attack"), "hit": ("hit", "hurt", "damage"),
    "death": ("death", "die", "fall"), "punch": ("punch",), "block": ("block",),
    "wave": ("wave",), "crouch": ("crouch",),
}
LOOP_HINTS = ("idle", "walk", "run", "jog", "sprint", "strafe", "crouch", "loop")

def fail(message: str, code: int = 2) -> None:
    print(f"ERROR: {message}", file=sys.stderr, flush=True)
    raise SystemExit(code)

def slugify(value: str) -> str:
    value = re.sub(r"[^a-z0-9_-]+", "_", value.strip().lower().replace(" ", "_"))
    return re.sub(r"_+", "_", value).strip("_-") or "animacion"

def normalize_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower().replace("mixamorig", ""))

def find_right_hand(armature: Any) -> Any | None:
    accepted = {"righthand", "handright", "handr", "rhand", "righthandend"}
    for bone in armature.data.bones:
        normalized = normalize_name(bone.name)
        if normalized in accepted or normalized.endswith("righthand"):
            return bone
    return None

def mesh_objects(scene: Any, armature: Any) -> list[Any]:
    shapes = {bone.custom_shape for bone in armature.pose.bones if bone.custom_shape}
    return [obj for obj in scene.objects if obj.type == "MESH" and obj not in shapes and not obj.hide_render]

def bounds_points(meshes: list[Any]) -> list[Vector]:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in meshes:
        evaluated = obj.evaluated_get(depsgraph)
        points.extend(evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box)
    if not points:
        fail("No se encontraron mallas renderizables.")
    return points

def center_of(points: list[Vector]) -> Vector:
    return Vector((
        (min(p.x for p in points) + max(p.x for p in points)) * 0.5,
        (min(p.y for p in points) + max(p.y for p in points)) * 0.5,
        (min(p.z for p in points) + max(p.z for p in points)) * 0.5,
    ))

def parent_preserving_world(obj: Any, parent: Any) -> None:
    world = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_world = world

def attach_stick(armature: Any, height: float) -> tuple[Any | None, str | None]:
    hand = find_right_hand(armature)
    if hand is None:
        return None, "No se encontro RightHand; se omitio el palo."
    pose_bone = armature.pose.bones.get(hand.name)
    if pose_bone is None:
        return None, f"El hueso {hand.name} no tiene pose; se omitio el palo."
    length, radius = max(height * 0.44, 0.2), max(height * 0.012, 0.008)
    hand_world = armature.matrix_world @ pose_bone.matrix @ Vector((0.0, 0.0, 0.0))
    center = hand_world + Vector((0.0, 0.0, -length * 0.24))
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=radius, depth=length,
                                        end_fill_type="NGON", location=center)
    stick = bpy.context.object
    stick.name = "ArmaInicial_Palo"
    material = bpy.data.materials.new("Madera_Palo_Inicial")
    material.diffuse_color = (0.20, 0.085, 0.035, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader:
        shader.inputs["Base Color"].default_value = material.diffuse_color
        shader.inputs["Roughness"].default_value = 0.92
    stick.data.materials.append(material)
    world = stick.matrix_world.copy()
    stick.parent, stick.parent_type, stick.parent_bone = armature, "BONE", hand.name
    stick.matrix_world = world
    bpy.context.view_layer.update()
    return stick, None

def select_actions(available: list[Any]) -> tuple[list[Any], list[str]]:
    if not ANIM_FILTERS or ANIM_FILTERS == ["all"]:
        return sorted(available, key=lambda a: a.name.lower()), []
    selected, missing = [], []
    for requested in ANIM_FILTERS:
        aliases = ALIASES.get(requested, (requested.replace("_", ""),))
        matches = [a for a in available if any(alias in normalize_name(a.name) for alias in aliases)]
        if not matches:
            missing.append(requested)
        for action in matches:
            if action not in selected:
                selected.append(action)
    return sorted(selected, key=lambda a: a.name.lower()), missing

def set_action(armature: Any, action: Any) -> None:
    data = armature.animation_data or armature.animation_data_create()
    for track in data.nla_tracks:
        track.mute = True
    data.action = action
    slots = getattr(action, "slots", None)
    if slots and hasattr(data, "action_slot"):
        try:
            data.action_slot = slots[0]
        except (TypeError, RuntimeError):
            pass

def is_loop(name: str) -> bool:
    normalized = normalize_name(name)
    return any(hint in normalized for hint in LOOP_HINTS)

def sample_times(action: Any | None) -> list[float]:
    if action is None:
        return [1.0]
    start, end = action.frame_range
    denominator = FRAMES if is_loop(action.name) else max(FRAMES - 1, 1)
    step = (float(end) - float(start)) / denominator
    return [float(start) + step * i for i in range(FRAMES)]

def set_frame(scene: Any, frame: float) -> None:
    whole = math.floor(frame)
    scene.frame_set(whole, subframe=frame - whole)
    bpy.context.view_layer.update()

def configure_camera(scene: Any, target: Vector, radius: float, height: float) -> None:
    data = bpy.data.cameras.new("SpriteCamera")
    data.type = "ORTHO"
    data.ortho_scale = max(radius * 2.30, height * 1.12, 0.5)
    camera = bpy.data.objects.new("SpriteCamera", data)
    scene.collection.objects.link(camera)
    camera.location = target + Vector((0.0, -radius * 3.4, radius * 1.65))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    for name, energy, rotation in (
        ("Sprite_Key", 2.8, (42.0, -20.0, -32.0)),
        ("Sprite_Rim", 1.4, (62.0, 0.0, 145.0)),
    ):
        light_data = bpy.data.lights.new(name, type="SUN")
        light_data.energy = energy
        light = bpy.data.objects.new(name, light_data)
        light.rotation_euler = tuple(math.radians(x) for x in rotation)
        scene.collection.objects.link(light)
    world = bpy.data.worlds.new("SpriteWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.30, 0.32, 0.37, 1.0)
    scene.world = world

def configure_render(scene: Any) -> None:
    # CPU Cycles funciona en runners headless sin GPU/OpenGL.
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(os.environ.get("RENDER_SAMPLES", "8"))
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = TAM
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.compression = 15

def palette_sample(sheets: list[tuple[str, Image.Image, int, bool]]) -> Image.Image:
    pixels = []
    for _, sheet, _, _ in sheets:
        for y in range(0, sheet.height, 3):
            for x in range(0, sheet.width, 3):
                r, g, b, alpha = sheet.getpixel((x, y))
                if alpha > 16:
                    pixels.append((r, g, b))
    if not pixels:
        fail("El render produjo imagenes completamente transparentes.")
    if len(pixels) > 250_000:
        pixels = pixels[::math.ceil(len(pixels) / 250_000)]
    sample = Image.new("RGB", (len(pixels), 1))
    sample.putdata(pixels)
    return sample.quantize(colors=COLORES, method=Image.Quantize.MEDIANCUT)

def stylize(sheet: Image.Image, palette: Image.Image) -> Image.Image:
    alpha = sheet.getchannel("A")
    colors = sheet.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE).convert("RGBA")
    colors.putalpha(alpha)
    outline_alpha = alpha.filter(ImageFilter.MaxFilter(3))
    outline = Image.new("RGBA", sheet.size, (*OUTLINE, 0))
    outline.putalpha(outline_alpha)
    outline.alpha_composite(colors)
    return outline

def make_godot_resource(animations: list[dict[str, Any]]) -> str:
    resources, definitions = [], []
    for index, animation in enumerate(animations):
        resources.append(f'[ext_resource type="Texture2D" path="{GODOT_PREFIX}{animation["file"]}" id="t{index}"]')
        for direction_index, direction in enumerate(DIRECTIONS):
            frame_ids = []
            for frame_index in range(animation["frames"]):
                sub_id = f"a{index}_{direction_index}_{frame_index}"
                resources.append(
                    f'[sub_resource type="AtlasTexture" id="{sub_id}"]\n'
                    f'atlas = ExtResource("t{index}")\n'
                    f'region = Rect2({frame_index * PIXEL}, {direction_index * PIXEL}, {PIXEL}, {PIXEL})'
                )
                frame_ids.append(f'{{"duration": 1.0, "texture": SubResource("{sub_id}")}}')
            name = f'{animation["name"]}_{direction.lower()}'
            definitions.append(
                f'{{"frames": [{", ".join(frame_ids)}], "loop": {str(animation["loop"]).lower()}, '
                f'"name": &"{name}", "speed": {FPS:.3f}}}'
            )
    return (
        f'[gd_resource type="SpriteFrames" load_steps={1 + len(resources)} format=3]\n\n'
        + "\n\n".join(resources) + "\n\n[resource]\nanimations = [\n\t"
        + ",\n\t".join(definitions) + "\n]\n"
    )

def build_contact_sheet(animations: list[dict[str, Any]], output: Path) -> None:
    if not animations:
        return
    contact = Image.new("RGBA", (PIXEL * 8, PIXEL * len(animations)), (28, 25, 33, 255))
    for row, animation in enumerate(animations):
        with Image.open(output / animation["file"]) as source:
            source = source.convert("RGBA")
            for col in range(8):
                frame = source.crop((0, col * PIXEL, PIXEL, (col + 1) * PIXEL))
                contact.alpha_composite(frame, (col * PIXEL, row * PIXEL))
    contact.save(output / "preview_contact_sheet.png")

def main() -> int:
    if not MODELO.is_file():
        fail(f"No existe el modelo GLB: {MODELO}")
    if PIXEL < 24 or PIXEL > 256 or PIXEL % 8:
        fail("PIXEL debe estar entre 24 y 256 y ser multiplo de 8.")
    if FRAMES < 2 or FRAMES > 24:
        fail("FRAMES debe estar entre 2 y 24.")
    if not 2 <= COLORES <= 256:
        fail("COLORES debe estar entre 2 y 256.")
    if FPS <= 0 or FPS > 60:
        fail("FPS debe estar entre 0 y 60.")
    if len(OUTLINE) != 3 or any(c < 0 or c > 255 for c in OUTLINE):
        fail("OUTLINE_RGB debe contener tres canales entre 0 y 255.")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not hasattr(bpy.ops.import_scene, "gltf"):
        try:
            bpy.ops.preferences.addon_enable(module="io_scene_gltf2")
        except Exception as exc:
            fail(f"No esta disponible el importador glTF de Blender: {exc}")
    try:
        bpy.ops.import_scene.gltf(filepath=str(MODELO.resolve()))
    except Exception as exc:
        fail(f"Blender no pudo importar el GLB: {exc}")

    scene = bpy.context.scene
    armatures = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    armature = max(armatures, key=lambda obj: len(obj.pose.bones), default=None)
    if armature is None:
        fail("El GLB no contiene armature/esqueleto; se requiere un modelo riggeado.")
    if len(armature.pose.bones) < 2:
        fail("El esqueleto tiene menos de dos huesos.")
    meshes = mesh_objects(scene, armature)
    if not meshes:
        fail("El modelo no contiene mallas visibles.")

    bpy.context.view_layer.update()
    initial_points = bounds_points(meshes)
    pivot = bpy.data.objects.new("CharacterRotationPivot", None)
    scene.collection.objects.link(pivot)
    pivot.location = center_of(initial_points)
    initial_height = max(p.z for p in initial_points) - min(p.z for p in initial_points)
    if initial_height <= 0.001:
        fail("La altura del personaje es cero o demasiado pequena.")
    for obj in list(scene.objects):
        if obj is pivot or obj.parent is not None or obj.type in {"CAMERA", "LIGHT"}:
            continue
        parent_preserving_world(obj, pivot)

    warnings = []
    stick_attached = False
    if PALO:
        stick, warning = attach_stick(armature, initial_height)
        if stick:
            meshes.append(stick)
            stick_attached = True
        if warning:
            warnings.append(warning)

    bpy.context.view_layer.update()
    points = bounds_points(meshes)
    target = center_of(points)
    radius = max((point - target).length for point in points)
    height = max(p.z for p in points) - min(p.z for p in points)
    configure_camera(scene, target, radius, height)
    configure_render(scene)

    available = list(bpy.data.actions)
    actions, missing = select_actions(available)
    if missing:
        warnings.append("Filtros sin clip coincidente: " + ", ".join(missing))
    if available and not actions:
        fail("Ningun clip coincide con ANIMS. Disponibles: " + ", ".join(a.name for a in available))
    if not actions:
        warnings.append("El GLB no incluye acciones; se renderizara la pose actual.")
        actions = [None]

    SALIDA.mkdir(parents=True, exist_ok=True)
    for old in SALIDA.glob("*.png"):
        old.unlink()
    for old in (SALIDA / "player_frames.tres", SALIDA / "manifest.json"):
        if old.exists():
            old.unlink()

    temporary = (SALIDA / "_render_tmp.png").resolve()
    raw_sheets = []
    for action_index, action in enumerate(actions):
        action_name = action.name if action else "pose"
        if action:
            set_action(armature, action)
        moments = sample_times(action)
        sheet = Image.new("RGBA", (PIXEL * len(moments), PIXEL * 8), (0, 0, 0, 0))
        for row in range(8):
            pivot.rotation_euler.z = math.radians(45.0 * ((row + DIRECTION_OFFSET) % 8))
            for col, frame in enumerate(moments):
                set_frame(scene, frame)
                scene.render.filepath = str(temporary)
                bpy.ops.render.render(write_still=True)
                with Image.open(temporary) as rendered:
                    reduced = rendered.convert("RGBA").resize((PIXEL, PIXEL), Image.Resampling.BOX)
                reduced.putalpha(reduced.getchannel("A").point(lambda value: 255 if value > 112 else 0))
                sheet.alpha_composite(reduced, (col * PIXEL, row * PIXEL))
        slug = slugify(action_name)
        if any(entry[0] == slug for entry in raw_sheets):
            slug = f"{slug}_{action_index + 1}"
        raw_sheets.append((slug, sheet, len(moments), is_loop(action_name)))
        print(f"Renderizado: {action_name} -> {slug} ({len(moments)} frames x 8 direcciones)", flush=True)
    if temporary.exists():
        temporary.unlink()

    palette = palette_sample(raw_sheets)
    manifest_animations = []
    for slug, sheet, frame_count, loop in raw_sheets:
        filename = f"{slug}.png"
        stylize(sheet, palette).save(SALIDA / filename, optimize=True)
        manifest_animations.append({
            "name": slug, "file": filename, "frames": frame_count, "loop": loop, "speed": FPS
        })

    (SALIDA / "player_frames.tres").write_text(make_godot_resource(manifest_animations), encoding="utf-8")
    build_contact_sheet(manifest_animations, SALIDA)
    manifest = {
        "pipeline": "World Laboratory Low-Poly Character Sprite Pipeline",
        "version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_model": MODELO.name,
        "source_platform": "LowPolyCrate",
        "source_asset": "Animated Villager 01 or compatible rigged GLB",
        "source_asset_url": "https://lowpolycrate.com/assets/animated-villager-01",
        "license_note": "Use the source model under its own license. This artifact contains derived sprite sheets, not the source GLB.",
        "pixel_size": PIXEL, "frames_per_animation": FRAMES, "palette_colors": COLORES,
        "fps": FPS, "stick_attached": stick_attached, "directions": DIRECTIONS,
        "direction_offset": DIRECTION_OFFSET, "godot_resource": "player_frames.tres",
        "godot_resource_prefix": GODOT_PREFIX, "animations": manifest_animations, "warnings": warnings,
    }
    (SALIDA / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"LISTO: {len(manifest_animations)} hojas; {len(manifest_animations) * 8} animaciones Godot.", flush=True)
    print(f"Salida: {SALIDA.resolve()}", flush=True)
    return 0

if __name__ == "__main__":
    # bpy 4.2 puede provocar un segfault durante la finalización de Python en runners headless,
    # después de haber guardado toda la salida. Salimos limpiamente tras vaciar los streams.
    exit_code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(exit_code)
