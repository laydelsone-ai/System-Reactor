# Starter Adventurer — visual prototype

This folder documents an isolated art prototype for the opening character concept in World Laboratory.

## Look and equipment

- Silver-white, slightly spiky hair and crimson eyes.
- Plain slate-blue tunic, dark trousers, worn brown boots and a narrow belt.
- No armor, cloak, shield or sword.
- A simple wooden stick is included as a visual prop; it is not connected to combat or inventory systems.

## Generated assets

The workflow generates:

- **modelo/personaje.glb** — rigged character with idle, walk, jog, sprint, stick_ready and stick_swing clips.
- **build/personaje.blend** — editable Blender source file.
- **sprites/*.png** — one sprite sheet per animation, with eight rows in S, SE, E, NE, N, NW, W, SW order.
- **sprites/manifest.json** — tile size, direction order and animation names.

The initial render is made at 128×128 per frame, quantized to a consistent limited palette per animation, then enlarged with nearest-neighbor filtering. It is a lightweight pixel-art treatment, not hand-pixeled artwork.

## Build

After merging the workflow into the repository default branch, open Actions, select **Starter Character - 3D to 8-Direction Sprites**, and run it. The workflow uses the Ubuntu-packaged Blender executable and a small Python/Pillow virtual environment. No local Blender installation is required on the phone.

All files are visual assets only. Do not treat this prototype as implementation of HP, damage, combat, loot, equipment progression or inventory. Those systems remain governed by the repository SR specifications and are outside this art pipeline.
