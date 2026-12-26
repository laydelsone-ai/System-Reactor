# World Laboratory — Low-Poly character to pixel sprites

This branch adds a reproducible pipeline that converts a rigged humanoid GLB into eight-direction pixel-art sprite sheets and a Godot 4 `SpriteFrames` resource.

## Starter character

The default render uses **Animated Villager 01** from LowPolyCrate:

- Character page: https://lowpolycrate.com/assets/animated-villager-01
- Direct GLB used by the workflow: https://lowpolycrate.com/api/v1/models/animated-villager-01.glb
- The source asset page describes a humanoid Mixamo-style skeleton and animation clips such as Idle, Walk, Walk Back, Strafe Left/Right, Run, Sprint, Jump, sword attacks, Hit and Death.
- The source model is downloaded only on the GitHub Actions runner. The model itself is **not** included in the produced artifact or committed to this repository. The artifact contains derived sprite sheets and the Godot resource.

Review the model's current license on its source page before using or modifying the source model. Keep the GLB out of public artifacts; do not repackage the source model as a standalone asset.

## Run from GitHub Actions

Open **Actions → Low-Poly Character -> Pixel Sprites → Run workflow**. The default inputs use the free LowPolyCrate starter model. You may supply a direct URL to another GLB only when it is accessible to the GitHub runner and includes a humanoid armature plus animations.

Default output:

- `assets/sprites/player/idle.png`, `walk.png` and one sheet per matched action.
- Each PNG is a horizontal strip of frames and has eight rows ordered `S, SE, E, NE, N, NW, W, SW`.
- `assets/sprites/player/player_frames.tres` contains Godot animation names such as `walk_s`, `walk_se`, `idle_e` and `slash_nw`.
- `manifest.json` records source, settings, selected clips and warnings.
- `preview_contact_sheet.png` shows the first frame of every animation across all directions.

Extract the artifact at the project root, preserving `assets/sprites/player/`. Then load `res://assets/sprites/player/player_frames.tres` in an `AnimatedSprite2D` node.

## Defaults and tuning

| Setting | Default | Purpose |
|---|---:|---|
| Pixel size | 96 | Frame width and height |
| Frames per clip | 8 | Number of samples from each action |
| Palette | 32 | Shared palette across the whole character |
| Supersampling | 4× | Render at 384×384 before pixel reduction |
| FPS | 10 | Godot animation playback speed |
| Directions | 8 | Eight-direction direction set |
| Stick | Enabled | Adds a wooden stick to the right hand when a compatible bone exists |

The renderer uses Blender Python 4.2.0 and CPU Cycles to support headless GitHub runners without a GPU. The 1-pixel outside contour and shared quantized palette are applied consistently to all frames.

## Compatibility and validation

- `tools/glb_inspect.py` checks the GLB 2.0 header, meshes, skin/joints and animation count before Blender starts.
- `tools/render_sprites.py` imports the GLB, finds the right-hand bone using normalized names (including `mixamorig:RightHand`), preserves world transforms while parenting objects to a rotation pivot, renders eight directions and emits a Godot resource.
- `tools/validate_sprite_output.py` checks PNG dimensions/alpha, eight directions, resource references and all expected Godot animation names.
- `tests/python/test_character_pipeline.py` exercises the GLB parser and sprite output validator without requiring Blender.

A successful Python utility test is not a substitute for a completed Blender render. The GitHub Actions job must pass all stages and upload the artifact before the pipeline is considered verified.

## Custom characters

Create or customize a humanoid in LowPolyCrate Character Studio, export it as GLB with its rig and animation clips, then run the workflow using the direct GLB download URL. Keep the same Mixamo-style right-hand bone name if you want the optional stick to attach automatically. If the source character faces a different base direction, use `DIRECTION_OFFSET` in the workflow environment to correct row labels after checking the contact sheet.
