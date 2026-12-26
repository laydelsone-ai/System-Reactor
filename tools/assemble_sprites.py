"""Build crisp, limited-palette 8-direction sprite sheets from rendered frames."""
from __future__ import annotations

import json
import os
from pathlib import Path

from PIL import Image

ROOT = Path(os.environ.get("CHARACTER_ROOT", ".")).resolve()
FRAME_ROOT = ROOT / "build" / "frames"
OUTPUT_ROOT = ROOT / "sprites"
TILE = int(os.environ.get("TAM", "256"))
SOURCE_TILE = int(os.environ.get("RENDER_SIZE", "128"))
FRAMES = int(os.environ.get("FRAMES", "8"))
PALETTE_COLORS = int(os.environ.get("PALETTE_COLORS", "40"))
DIRECTIONS = ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]

if FRAMES < 2:
    raise SystemExit("FRAMES debe ser al menos 2 para conservar el ciclo de animación.")
if TILE < SOURCE_TILE:
    raise SystemExit("TAM debe ser igual o mayor que RENDER_SIZE.")
if not FRAME_ROOT.is_dir():
    raise SystemExit(f"No existe el directorio de fotogramas: {FRAME_ROOT}")

OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
manifest = {
    "tile_size": TILE,
    "source_tile_size": SOURCE_TILE,
    "frames_per_direction": FRAMES,
    "directions": DIRECTIONS,
    "pixel_filter": "nearest",
    "palette_colors_per_animation": PALETTE_COLORS,
    "animations": {},
}

for action_dir in sorted(path for path in FRAME_ROOT.iterdir() if path.is_dir()):
    # Quantize the whole animation sheet together so the palette remains stable across frames.
    sheet = Image.new(
        "RGBA",
        (SOURCE_TILE * FRAMES, SOURCE_TILE * len(DIRECTIONS)),
        (0, 0, 0, 0),
    )
    for row, direction in enumerate(DIRECTIONS):
        for column in range(FRAMES):
            frame_path = action_dir / f"{direction}_{column:03d}.png"
            if not frame_path.is_file():
                raise SystemExit(f"Falta el fotograma: {frame_path}")
            with Image.open(frame_path) as source:
                frame = source.convert("RGBA")
                if frame.size != (SOURCE_TILE, SOURCE_TILE):
                    frame = frame.resize((SOURCE_TILE, SOURCE_TILE), Image.Resampling.LANCZOS)
                sheet.alpha_composite(frame, (column * SOURCE_TILE, row * SOURCE_TILE))

    alpha = sheet.getchannel("A")
    palette = sheet.convert("RGB").quantize(
        colors=PALETTE_COLORS,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    )
    pixel_art = palette.convert("RGB").convert("RGBA")
    pixel_art.putalpha(alpha)
    if TILE != SOURCE_TILE:
        pixel_art = pixel_art.resize(
            (TILE * FRAMES, TILE * len(DIRECTIONS)),
            Image.Resampling.NEAREST,
        )

    name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in action_dir.name)
    target = OUTPUT_ROOT / f"{name}.png"
    pixel_art.save(target, optimize=True)
    manifest["animations"][name] = {
        "file": target.name,
        "size": [TILE * FRAMES, TILE * len(DIRECTIONS)],
        "source_tile_size": SOURCE_TILE,
        "directions_order": DIRECTIONS,
        "frames_per_direction": FRAMES,
    }
    print(f"OK spritesheet: {target}")

if not manifest["animations"]:
    raise SystemExit("No se generó ninguna animación.")
with (OUTPUT_ROOT / "manifest.json").open("w", encoding="utf-8") as handle:
    json.dump(manifest, handle, indent=2, ensure_ascii=False)
print(f"OK manifest: {OUTPUT_ROOT / 'manifest.json'}")
