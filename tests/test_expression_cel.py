import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/pet-creator/skills/create-pet-assets/scripts"


class ExpressionCelTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.pose = Image.new("RGBA", (16, 16))
        ink = ImageDraw.Draw(self.pose)
        ink.rectangle((2, 2, 13, 13), fill="#346677")
        ink.rectangle((3, 5, 12, 8), fill="white")
        ink.line((8, 3, 8, 10), fill="orange")  # Gripper crossing the visor
        self.pose.putpixel((3, 5), (255, 255, 255, 100))
        self.pose.save(self.root / "watch.png")
        self.drawing = Image.new("RGBA", self.pose.size, "black")
        self.drawing.putpixel((4, 5), (0, 0, 0, 0))
        self.drawing.save(self.root / "drawing.png")
        self.mask = Image.new("L", self.pose.size)
        brush = ImageDraw.Draw(self.mask)
        brush.rectangle((3, 5, 12, 6), fill=255)
        brush.line((8, 3, 8, 10), fill=0)
        self.mask.putpixel((5, 6), 128)
        self.mask.putpixel((0, 0), 255)
        self.mask.save(self.root / "mask.png")

    def run_script(self, script, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / script), *args], cwd=self.root,
                              capture_output=True, text=True)

    def make_cel(self):
        return self.run_script("make_expression_cel.py", "watch.png", "drawing.png", "mask.png", "squint.png")

    def test_masked_visor_packs_with_its_original_anchor_and_hold_length(self):
        result = self.make_cel()
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = self.pose.copy()
        for x in range(3, 13):
            for y in (5, 6):
                if x != 8 and (x, y) != (4, 5):
                    shade = 127 if (x, y) == (5, 6) else 0
                    expected.putpixel((x, y), (shade, shade, shade, self.pose.getpixel((x, y))[3]))
        with Image.open(self.root / "squint.png") as cel:
            self.assertEqual(cel.tobytes(), expected.tobytes())
        spec = {"name": "Scout", "frame_size": [16, 16], "anchor": [8, 13], "animations": {
            "inspect": {"loop": False, "frame_ms": [240, 560], "frames": ["watch.png", "squint.png"]}}}
        (self.root / "source.json").write_text(json.dumps(spec), encoding="utf-8")
        result = self.run_script("pack_pet.py", "source.json", "pack")
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.root / "pack/pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["anchor"], spec["anchor"])
        frames = manifest["animations"]["inspect"]["frames"]
        self.assertEqual([f["duration_ms"] for f in frames], [240, 560])
        with Image.open(self.root / "pack/sprites.png") as atlas:
            for frame, sprite in zip(frames, (self.pose, expected)):
                x, y = frame["x"], frame["y"]
                self.assertEqual(atlas.crop((x, y, x + 16, y + 16)).tobytes(), sprite.tobytes())

    def test_rejects_mismatched_canvas_and_empty_mask(self):
        for mask, message in [(Image.new("L", (8, 8), 255), "same canvas size"),
                              (Image.new("RGBA", self.pose.size, (255, 255, 255, 0)), "No visible pixels")]:
            with self.subTest(message=message):
                mask.save(self.root / "mask.png")
                result = self.make_cel()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse((self.root / "squint.png").exists())

    def test_preserves_an_existing_output(self):
        target = self.root / "squint.png"
        target.write_bytes(b"existing cel")
        self.assertNotEqual(self.make_cel().returncode, 0)
        self.assertEqual(target.read_bytes(), b"existing cel")
