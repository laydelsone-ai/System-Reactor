from __future__ import annotations
import json, struct, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from glb_inspect import GLBError, read_glb, validate_glb
from validate_sprite_output import validate_output

class GLBInspectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def make_glb(self, document, name="fixture.glb"):
        payload = json.dumps(document, separators=(",", ":")).encode("utf-8")
        payload += b" " * ((4 - len(payload) % 4) % 4)
        chunk = struct.pack("<II", len(payload), 0x4E4F534A) + payload
        raw = struct.pack("<4sII", b"glTF", 2, 12 + len(chunk)) + chunk
        path = Path(self.temp.name) / name
        path.write_bytes(raw)
        return path

    def test_accepts_rigged_animated_glb(self):
        path = self.make_glb({
            "asset": {"version": "2.0"}, "meshes": [{"primitives": []}],
            "nodes": [{"name": "root"}, {"name": "hips"}],
            "skins": [{"name": "humanoid", "joints": [0, 1]}],
            "animations": [{"name": "Idle", "channels": [], "samplers": []}],
        })
        result = validate_glb(path)
        self.assertEqual(result["skins"], 1)
        self.assertEqual(result["animations"], 1)

    def test_rejects_model_without_skin(self):
        path = self.make_glb({
            "asset": {"version": "2.0"}, "meshes": [{"primitives": []}],
            "nodes": [{"name": "root"}], "animations": [{"name": "Idle"}],
        })
        with self.assertRaises(GLBError):
            validate_glb(path)

    def test_rejects_corrupt_header(self):
        path = Path(self.temp.name) / "broken.glb"
        path.write_bytes(b"not a glb file")
        with self.assertRaises(GLBError):
            read_glb(path)

    def test_rejects_incorrect_total_length(self):
        path = self.make_glb({"asset": {"version": "2.0"}, "meshes": [{}]})
        raw = bytearray(path.read_bytes())
        struct.pack_into("<I", raw, 8, len(raw) + 1)
        path.write_bytes(raw)
        with self.assertRaises(GLBError):
            read_glb(path)

class SpriteOutputValidatorTests(unittest.TestCase):
    def test_validates_godot_spriteframes_and_eight_directions(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            sheet = Image.new("RGBA", (24, 64), (0, 0, 0, 0))
            for row in range(8):
                for y in range(row * 8, (row + 1) * 8):
                    for x in range(8, 16):
                        sheet.putpixel((x, y), (210, 120, 60, 255))
            sheet.save(root / "idle.png")
            directions = ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]
            animations = [{"name": "idle", "file": "idle.png", "frames": 3, "loop": True}]
            (root / "manifest.json").write_text(json.dumps({
                "pixel_size": 8, "directions": directions, "animations": animations
            }), encoding="utf-8")
            definitions = [
                f'{{"frames": [], "loop": true, "name": &"idle_{direction.lower()}", "speed": 10.0}}'
                for direction in directions
            ]
            (root / "player_frames.tres").write_text(
                '[gd_resource type="SpriteFrames" load_steps=2 format=3]\n'
                '[ext_resource type="Texture2D" path="res://assets/sprites/player/idle.png" id="t0"]\n'
                '[resource]\nanimations = [' + ", ".join(definitions) + ']\n',
                encoding="utf-8",
            )
            result = validate_output(root)
            self.assertTrue(result["ok"])
            self.assertEqual(result["godot_animations"], 8)

if __name__ == "__main__":
    unittest.main(verbosity=2)
