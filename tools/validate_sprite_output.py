#!/usr/bin/env python3
"""Validate generated sprite sheets and the Godot SpriteFrames resource."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
from typing import Any

def validate_output(directory: str | Path) -> dict[str, Any]:
    root = Path(directory)
    manifest_path, resource_path = root / "manifest.json", root / "player_frames.tres"
    if not manifest_path.is_file():
        raise ValueError("Falta manifest.json.")
    if not resource_path.is_file():
        raise ValueError("Falta player_frames.tres.")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"manifest.json no se puede leer: {exc}") from exc
    pixel = int(manifest.get("pixel_size", 0))
    directions, animations = manifest.get("directions") or [], manifest.get("animations") or []
    if pixel < 8:
        raise ValueError(f"Resolucion de frame no valida: {pixel}.")
    if len(directions) != 8:
        raise ValueError(f"Se esperaban 8 direcciones, hay {len(directions)}.")
    if not animations:
        raise ValueError("El manifiesto no declara animaciones.")
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("Pillow es necesario para validar los PNG.") from exc
    resource = resource_path.read_text(encoding="utf-8")
    if 'type="SpriteFrames"' not in resource:
        raise ValueError("player_frames.tres no es un recurso SpriteFrames.")
    checked = []
    for animation in animations:
        filename, frame_count = str(animation.get("file", "")), int(animation.get("frames", 0))
        if not filename or frame_count < 1:
            raise ValueError(f"Entrada de animacion incompleta: {animation!r}")
        image_path = root / filename
        if not image_path.is_file():
            raise ValueError(f"Falta la hoja de sprites: {filename}.")
        with Image.open(image_path) as image:
            expected_size = (pixel * frame_count, pixel * len(directions))
            if image.size != expected_size:
                raise ValueError(f"{filename}: dimensiones {image.size}, esperadas {expected_size}.")
            if image.mode != "RGBA":
                raise ValueError(f"{filename}: se esperaba PNG RGBA, se obtuvo {image.mode}.")
            if image.getchannel("A").getbbox() is None:
                raise ValueError(f"{filename}: la hoja es completamente transparente.")
        if filename not in resource:
            raise ValueError(f"La hoja {filename} no esta enlazada desde player_frames.tres.")
        checked.append(filename)
    names = re.findall(r'"name"\s*:\s*&"([^"]+)"', resource)
    expected_count = len(animations) * len(directions)
    if len(names) != expected_count:
        raise ValueError(f"SpriteFrames declara {len(names)} animaciones; se esperaban {expected_count}.")
    for animation in animations:
        for direction in directions:
            expected = f'{animation["name"]}_{str(direction).lower()}'
            if expected not in names:
                raise ValueError(f"Falta la animacion Godot {expected}.")
    return {
        "ok": True, "animations": len(animations), "directions": len(directions),
        "godot_animations": len(names),
        "frames_total": sum(int(item["frames"]) for item in animations) * len(directions),
        "files": checked + [resource_path.name, manifest_path.name],
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        result = validate_output(args.directory)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"ERROR SPRITES: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
