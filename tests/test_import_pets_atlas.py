import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw


IMPORTER = (
    Path(__file__).resolve().parents[1]
    / "plugins/pet-creator/skills/create-pet-assets/scripts/import_pets_atlas.py"
)


class ImportPetsAtlasTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "portable pack"

    def write_atlas(self, rows, suffix, *, dirty_padding=False, edge_pixel=None):
        image = Image.new("RGBA", (1536, 208 * rows))
        drawing = ImageDraw.Draw(image)
        for row, count in enumerate([6, 8, 8, 4, 5, 8, 6, 6, 6, 8, 8][:rows]):
            for column in range(count):
                x, y = column * 192, row * 208
                drawing.rectangle(
                    (x + 60, y + 25, x + 132, y + 191),
                    fill=(20 * row, 30 * column, 180, 255),
                )
        if dirty_padding:
            image.putpixel((192 * 6 + 1, 1), (1, 2, 3, 255))
        if edge_pixel is not None:
            image.putpixel(edge_pixel, (249, 1, 2, 128))
        atlas = self.root / f"input.{suffix}"
        image.save(atlas, lossless=True)
        return atlas

    def run_importer(self, source, *options):
        return subprocess.run(
            [sys.executable, str(IMPORTER), str(source), str(self.output), "--name", "Pebble", *options],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_imports_v1_png_with_all_animation_rows(self):
        result = self.run_importer(self.write_atlas(9, "png"))
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "Pebble")
        self.assertEqual(manifest["frame_size"], [192, 208])
        self.assertEqual(manifest["anchor"], [96, 191])
        self.assertEqual(sum(len(clip["frames"]) for clip in manifest["animations"].values()), 57)
        self.assertEqual([frame["duration_ms"] for frame in manifest["animations"]["idle"]["frames"]],
                         [280, 110, 110, 140, 140, 320])
        self.assertFalse(manifest["animations"]["jump"]["loop"])
        self.assertNotIn("look_directions", manifest)
        row_names = (
            "idle", "run_right", "run_left", "wave", "jump", "failed", "waiting", "working", "review",
        )
        with Image.open(self.output / manifest["sprite_sheet"]) as atlas:
            for row, name in enumerate(row_names):
                for column, frame in enumerate(manifest["animations"][name]["frames"]):
                    with self.subTest(clip=name, frame=column + 1):
                        self.assertEqual(
                            atlas.getpixel((frame["x"] + 70, frame["y"] + 30)),
                            (20 * row, 30 * column, 180, 255),
                        )

    def test_imports_v1_with_idle_art_on_a_cell_edge(self):
        result = self.run_importer(self.write_atlas(9, "png", edge_pixel=(70, 207)))
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["frame_size"], [194, 210])
        self.assertEqual(manifest["anchor"], [97, 208])
        frame = manifest["animations"]["idle"]["frames"][0]
        with Image.open(self.output / manifest["sprite_sheet"]) as atlas:
            x, y = frame["x"], frame["y"]
            self.assertEqual(atlas.getpixel((x + 71, y + 208)), (249, 1, 2, 128))
            self.assertEqual(atlas.getpixel((x + 71, y + 209))[3], 0)

    def test_imports_v2_with_edge_art_in_a_gaze_pose(self):
        source = self.write_atlas(11, "png", edge_pixel=(1535, 2110))
        result = self.run_importer(source, "--anchor", "191", "0")
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["frame_size"], [194, 210])
        self.assertEqual(manifest["anchor"], [192, 1])
        pose = manifest["look_directions"][-1]
        frame = manifest["animations"]["idle"]["frames"][0]
        with Image.open(self.output / manifest["sprite_sheet"]) as atlas:
            x, y = pose["x"], pose["y"]
            self.assertEqual(atlas.getpixel((x + 192, y + 31)), (249, 1, 2, 128))
            self.assertEqual(atlas.getpixel((x + 193, y + 31))[3], 0)
            self.assertEqual(atlas.getpixel((frame["x"] + 61, frame["y"] + 26)), (0, 0, 180, 255))
            self.assertEqual(atlas.getpixel((frame["x"] + 60, frame["y"] + 25))[3], 0)

    def test_rejects_an_anchor_outside_the_source_cell_even_when_padding_is_needed(self):
        source = self.write_atlas(9, "png", edge_pixel=(0, 207))
        result = self.run_importer(source, "--anchor", "192", "0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("anchor must be inside", result.stderr)
        self.assertFalse(self.output.exists())

    def test_imports_v2_webp_with_gaze_order_and_previews(self):
        result = self.run_importer(self.write_atlas(11, "webp"), "--interactive-preview", "--contact-sheet")
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        poses = manifest["look_directions"]
        self.assertEqual([pose["degrees"] for pose in poses], [i * 22.5 for i in range(16)])
        with Image.open(self.output / "sprites.png") as atlas:
            for index, pose in enumerate(poses):
                self.assertEqual(atlas.getpixel((pose["x"] + 70, pose["y"] + 30)),
                                 (20 * (9 + index // 8), 30 * (index % 8), 180, 255))
        for filename in ("preview.gif", "preview.html", "contact-sheet.png"):
            self.assertTrue((self.output / filename).is_file())

    def test_rejects_visible_pixels_in_an_unused_cell(self):
        result = self.run_importer(self.write_atlas(9, "png", dirty_padding=True))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("row 1, column 7", result.stderr)
        self.assertFalse(self.output.exists())

    def test_rejects_an_unknown_layout(self):
        result = self.run_importer(self.write_atlas(10, "png"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("1536", result.stderr)
        self.assertFalse(self.output.exists())
