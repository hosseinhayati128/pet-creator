import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw


PACKER = (
    Path(__file__).resolve().parents[1]
    / "plugins/pet-creator/skills/create-pet-assets/scripts/pack_pet.py"
)


class PackPetTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.output = self.root / "pack"
        self.source = self.root / "source.json"
        self.spec = {
            "name": "Pebble",
            "frame_size": [24, 20],
            "anchor": [12, 17],
            "animations": {
                "rest": {"loop": True, "frame_ms": 150, "frames": ["a.png", "b.png"]},
                "wave": {"loop": False, "frame_ms": 200, "frames": ["c.png"]},
            },
        }
        for filename, color in (("a.png", "red"), ("b.png", "green"), ("c.png", "blue")):
            image = Image.new("RGBA", (24, 20))
            ImageDraw.Draw(image).rectangle((6, 4, 17, 16), fill=color)
            image.save(self.root / filename)

    def run_packer(self):
        self.source.write_text(json.dumps(self.spec), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(PACKER), str(self.source), str(self.output)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_exports_portable_atlas_metadata_and_motion(self):
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], 1)
        self.assertEqual(manifest["frame_size"], [24, 20])
        self.assertEqual(manifest["anchor"], [12, 17])
        self.assertEqual(
            manifest["animations"]["rest"]["frames"],
            [{"x": 0, "y": 0, "duration_ms": 150}, {"x": 24, "y": 0, "duration_ms": 150}],
        )
        self.assertFalse(manifest["animations"]["wave"]["loop"])
        self.assertEqual(manifest["animations"]["wave"]["frames"][0]["y"], 20)
        with Image.open(self.output / manifest["sprite_sheet"]) as atlas:
            self.assertEqual(atlas.size, (48, 40))
            self.assertEqual(atlas.getpixel((10, 30)), (0, 0, 255, 255))
            self.assertEqual(atlas.getpixel((25, 21))[3], 0)
        with Image.open(self.output / "preview.gif") as preview:
            self.assertEqual(preview.n_frames, 3)
            preview.seek(2)
            self.assertEqual(preview.info["duration"], 200)

    def test_rejects_blank_frame_before_writing_pack(self):
        Image.new("RGBA", (24, 20)).save(self.root / "b.png")
        result = self.run_packer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("b.png", result.stderr)
        self.assertIn("transparent", result.stderr)
        self.assertFalse(self.output.exists())

    def test_rejects_frame_that_touches_cell_edge(self):
        image = Image.new("RGBA", (24, 20))
        ImageDraw.Draw(image).rectangle((0, 4, 17, 16), fill="red")
        image.save(self.root / "a.png")
        result = self.run_packer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("edge", result.stderr)
        self.assertFalse(self.output.exists())

    def test_keeps_existing_pack_on_rerun(self):
        self.output.mkdir()
        manifest = self.output / "pet.json"
        manifest.write_text("keep existing content", encoding="utf-8")
        result = self.run_packer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already exists", result.stderr)
        self.assertEqual(manifest.read_text(encoding="utf-8"), "keep existing content")


if __name__ == "__main__":
    unittest.main()
