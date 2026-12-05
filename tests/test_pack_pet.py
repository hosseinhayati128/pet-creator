import base64
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw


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

    def run_packer(self, *options):
        self.source.write_text(json.dumps(self.spec), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(PACKER), str(self.source), str(self.output), *options],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_turn_preview_shows_both_gait_phases_on_one_clock(self):
        self.assertEqual(self.run_packer().returncode, 0)
        gif = self.root / "turn.gif"
        command = [sys.executable, str(PACKER.with_name("preview_turn.py")), str(self.output / "pet.json"),
                   str(gif), "--incoming", "rest", "--outgoing", "rest", "--turns", "wave", "wave",
                   "--contacts", "0", "1", "--exit-frames", "1", "0", "--size", "24"]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(gif) as animation:
            samples = []
            for index in range(animation.n_frames):
                animation.seek(index)
                rgb = animation.convert("RGB")
                samples.append((rgb.getpixel((42, 10)), rgb.getpixel((126, 10)), animation.info["duration"]))
        red, green, blue = (255, 0, 0), (0, 128, 0), (0, 0, 255)
        self.assertEqual(samples, [(green, red, 150), (red, green, 150), (blue, blue, 200),
                                   (green, red, 150), (red, green, 150)])
        command[3] = str(self.root / "invalid.gif")
        command[command.index("--contacts") + 2] = "2"
        self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
        self.assertFalse(Path(command[3]).exists())

    def test_exports_portable_atlas_metadata_and_motion(self):
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], 1)
        self.assertNotIn("look_directions", manifest)
        self.assertNotIn("event_reactions", manifest)
        self.assertNotIn("drag_animation", manifest)
        self.assertNotIn("drag_anchor", manifest)
        self.assertNotIn("drag_sway_degrees", manifest)
        self.assertFalse((self.output / "drag-sway-preview.gif").exists())
        self.assertNotIn("idle_sleep", manifest)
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
        self.assertFalse((self.output / "size-preview.png").exists())
        self.assertFalse((self.output / "preview.html").exists())
        self.assertFalse((self.output / "contact-sheet.png").exists())

    def test_contact_sheet_contains_every_exported_frame(self):
        result = self.run_packer("--contact-sheet")
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(self.output / "contact-sheet.png") as sheet:
            self.assertEqual(sheet.format, "PNG")
            sheet.load()
            colors = {color for _, color in sheet.getcolors(maxcolors=sheet.width * sheet.height)}
        self.assertTrue({(255, 0, 0), (0, 128, 0), (0, 0, 255)} <= colors)

    def test_contact_sheet_fits_wide_labels(self):
        self.spec["name"] = "The Wonderful Woodland Warden and Willow Walker"
        self.spec["animations"] = {
            "Woodland Watcher Waves When Willow Walks West": self.spec["animations"]["rest"],
        }
        result = self.run_packer("--contact-sheet")
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(self.output / "contact-sheet.png") as sheet:
            for label, top, bottom in (("name", 8, 34), ("animation", 56, 78)):
                with self.subTest(label=label):
                    band = sheet.crop((0, top, sheet.width, bottom))
                    background = Image.new("RGB", band.size, sheet.getpixel((0, 0)))
                    bounds = ImageChops.difference(band, background).getbbox()
                    self.assertIsNotNone(bounds)
                    self.assertLessEqual(bounds[2], sheet.width - 16)

    def test_interactive_preview_embeds_the_exported_pack_safely(self):
        self.spec["name"] = "Rook </script><script>alert(1)</script>"
        self.spec["event_reactions"] = {"treasure.found": "wave"}
        result = self.run_packer("--interactive-preview")
        self.assertEqual(result.returncode, 0, result.stderr)
        html = (self.output / "preview.html").read_text(encoding="utf-8")
        payload = re.search(r'<script type="application/json" id="pet-pack">(.*?)</script>', html)
        self.assertIsNotNone(payload)
        pack = json.loads(payload.group(1))
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(pack["manifest"], manifest)
        self.assertEqual(pack["manifest"]["event_reactions"], {"treasure.found": "wave"})
        self.assertEqual(base64.b64decode(pack["atlas"].split(",", 1)[1]), (self.output / "sprites.png").read_bytes())
        self.assertNotIn("</script><script>alert(1)", html)

    def test_exports_size_preview_from_first_idle_frame(self):
        self.spec["animations"]["idle"] = {
            "loop": True, "frame_ms": 120, "frames": ["c.png", "b.png"]
        }
        baseline = self.output
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.output = self.root / "pack-with-sizes"
        result = self.run_packer("--preview-sizes", "12", "24", "48")
        self.assertEqual(result.returncode, 0, result.stderr)
        for filename in ("pet.json", "sprites.png", "preview.gif"):
            self.assertEqual(
                (self.output / filename).read_bytes(), (baseline / filename).read_bytes()
            )

        with Image.open(self.output / "size-preview.png") as preview:
            self.assertEqual(preview.format, "PNG")
            background = preview.getpixel((0, 0))
            samples = ((54, 27, 12, 10), (156, 22, 24, 20), (252, 12, 48, 40))
            for left, top, width, height in samples:
                with self.subTest(size=(width, height)):
                    self.assertEqual(preview.getpixel((left - 1, top)), background)
                    self.assertEqual(preview.getpixel((left, top - 1)), background)
                    self.assertNotEqual(preview.getpixel((left, top)), background)
                    self.assertNotEqual(preview.getpixel((left + width - 1, top + height - 1)), background)
                    self.assertEqual(preview.getpixel((left + width, top + height - 1)), background)
                    self.assertEqual(preview.getpixel((left, top + height)), background)
                    color = preview.getpixel((left + width // 2, top + height // 2))
                    self.assertGreater(color[2], 240)
                    self.assertLess(max(color[:2]), 10)

            # Downsampling blends the edge onto the matte. Upscaling retains the sharp source boundary.
            self.assertLess(preview.getpixel((56, 27))[2], preview.getpixel((56, 32))[2])
            self.assertNotEqual(preview.getpixel((56, 32)), (0, 0, 255))
            self.assertEqual(preview.getpixel((263, 32)), preview.getpixel((263, 12)))
            self.assertEqual(preview.getpixel((264, 32)), (0, 0, 255))

    def test_size_preview_prefers_first_loop_then_first_animation(self):
        animations = self.spec["animations"]
        for loops, expected in ((True, (255, 0, 0)), (False, (0, 0, 255))):
            with self.subTest(loops=loops):
                self.spec["animations"] = {
                    "wave": animations["wave"], "rest": {**animations["rest"], "loop": loops}
                }
                self.output = self.root / f"pack-loop-{loops}"
                result = self.run_packer("--preview-sizes", "24")
                self.assertEqual(result.returncode, 0, result.stderr)
                with Image.open(self.output / "size-preview.png") as preview:
                    self.assertEqual(preview.getpixel((60, 22)), expected)

    def test_rejects_invalid_preview_sizes_before_writing_pack(self):
        cases = (
            ((), "expected at least one argument"),
            (("abc",), "invalid int value"),
            (("0",), "from 1 to 1024"),
            (("-1",), "from 1 to 1024"),
            (("1025",), "from 1 to 1024"),
            (("96",) * 7, "up to 6"),
        )
        for sizes, message in cases:
            with self.subTest(sizes=sizes):
                result = self.run_packer("--preview-sizes", *sizes)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.output.exists())

    def test_exports_per_frame_durations_in_manifest_and_preview(self):
        self.spec["animations"]["rest"]["frame_ms"] = [2500, 70]
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [frame["duration_ms"] for frame in manifest["animations"]["rest"]["frames"]],
            [2500, 70],
        )
        with Image.open(self.output / "preview.gif") as preview:
            playback_times = []
            for index in range(preview.n_frames):
                preview.seek(index)
                playback_times.append(preview.info["duration"])
            self.assertEqual(playback_times, [2500, 70, 200])

    def test_rejects_incorrect_per_frame_durations(self):
        for durations, message in [
            ([100], "one duration per frame"),
            ([100, 150, 200], "one duration per frame"),
            ([100, True], "from 10 to 60000"),
            ([9, 100], "from 10 to 60000"),
            ([100, 60001], "from 10 to 60000"),
        ]:
            with self.subTest(durations=durations):
                self.spec["animations"]["rest"]["frame_ms"] = durations
                result = self.run_packer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.output.exists())

    def test_exports_look_directions_clockwise_from_up(self):
        for count in (4, 8, 16):
            with self.subTest(count=count):
                self.output = self.root / f"pack-{count}"
                self.spec["look_directions"] = ["a.png", "b.png", "c.png", "a.png"] * (count // 4)
                result = self.run_packer()
                self.assertEqual(result.returncode, 0, result.stderr)
                manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
                self.assertEqual(
                    manifest["look_directions"],
                    [{"degrees": 360 * index / count, "x": 24 * index, "y": 40}
                     for index in range(count)],
                )
                with Image.open(self.output / "sprites.png") as atlas:
                    self.assertEqual(atlas.size, (24 * count, 60))
                    self.assertEqual(atlas.getpixel((24 + 10, 50)), (0, 128, 0, 255))
                with Image.open(self.output / "preview.gif") as preview:
                    self.assertEqual(preview.n_frames, 3 + count)

    def test_rejects_invalid_look_pose_lists(self):
        for index, invalid in enumerate(("a.png", ["a.png"] * 3, ["a.png", "b.png", "", "c.png"])):
            with self.subTest(look_directions=invalid):
                self.output = self.root / f"invalid-{index}"
                self.spec["look_directions"] = invalid
                result = self.run_packer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("look_directions", result.stderr)
                self.assertFalse(self.output.exists())

    def test_exports_app_event_reactions_alongside_look_directions(self):
        self.spec["event_reactions"] = {"countdown.near_end": "wave", "task.done": "wave"}
        self.spec["look_directions"] = ["a.png", "b.png", "c.png", "a.png"]
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["event_reactions"], self.spec["event_reactions"])
        self.assertEqual(len(manifest["look_directions"]), 4)

    def test_previews_event_with_optional_surrounding_loop(self):
        self.spec["event_reactions"] = {"timer.lap": "wave"}
        for options, durations in [
            ([], [200]),
            (["--preview-loop", "rest"], [150, 150, 200, 150, 150]),
        ]:
            with self.subTest(options=options):
                self.output = self.root / f"pack-{len(options)}"
                result = self.run_packer("--preview-event", "timer.lap", *options)
                self.assertEqual(result.returncode, 0, result.stderr)
                with Image.open(self.output / "event-preview.gif") as preview:
                    times = []
                    for index in range(preview.n_frames):
                        preview.seek(index)
                        times.append(preview.info["duration"])
                    self.assertEqual(times, durations)

    def test_unlabeled_event_preview_preserves_scene_and_frame_timing(self):
        self.spec["event_reactions"] = {"review.opened": "wave"}
        result = self.run_packer("--preview-event", "review.opened", "--preview-loop", "rest",
                                 "--unlabeled-event-preview")
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(self.output / "event-preview.gif") as labeled, Image.open(
            self.output / "event-preview-unlabeled.gif"
        ) as blind:
            self.assertEqual(blind.n_frames, labeled.n_frames)
            self.assertEqual(blind.width, labeled.width)
            self.assertLess(blind.height, labeled.height)
            for index in range(blind.n_frames):
                blind.seek(index)
                labeled.seek(index)
                self.assertEqual(blind.info["duration"], labeled.info["duration"])
                scene = labeled.convert("RGB").crop((0, 0, blind.width, blind.height))
                self.assertEqual(scene.tobytes(), blind.convert("RGB").tobytes())

    def test_previews_first_timer_from_idle_into_work(self):
        self.spec["animations"]["working"] = {"loop": True, "frame_ms": 400, "frames": ["b.png"]}
        self.spec["event_reactions"] = {"timer.started": "wave"}
        result = self.run_packer("--preview-event", "timer.started", "--preview-loop", "rest",
                                 "--preview-return-loop", "working")
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(self.output / "event-preview.gif") as preview:
            self.assertEqual(preview.n_frames, 4)
            for i, duration in enumerate([150, 150, 200, 400]):
                preview.seek(i)
                self.assertEqual(preview.info["duration"], duration)

    def test_event_preview_at_display_size_preserves_cells_and_timing(self):
        self.spec["animations"]["idle"] = {"loop": True, "frame_ms": 450, "frames": ["a.png"]}
        self.spec["event_reactions"] = {"review.saved": "wave"}
        result = self.run_packer("--preview-event", "review.saved", "--preview-loop", "rest",
                                 "--preview-return-loop", "idle", "--event-preview-size", "96")
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(self.output / "event-preview-at-size.gif") as preview:
            self.assertEqual(preview.size, (96, 80))
            self.assertEqual(preview.n_frames, 4)
            for index, (duration, source) in enumerate(zip((150, 150, 200, 450), ("a.png", "b.png", "c.png", "a.png"))):
                preview.seek(index)
                self.assertEqual(preview.info["duration"], duration)
                with Image.open(self.root / source) as original:
                    frame = original.resize(preview.size, Image.Resampling.NEAREST)
                    scene = Image.new("RGB", preview.size, "#354559")
                    scene.paste(frame, mask=frame.getchannel("A"))
                self.assertEqual(preview.convert("RGB").tobytes(), scene.tobytes())

    def test_previews_a_named_clip_from_the_exported_atlas(self):
        self.assertEqual(self.run_packer().returncode, 0)
        manifest = self.output / "pet.json"
        preview_path = self.root / "rest.gif"
        result = subprocess.run(
            [sys.executable, str(PACKER.with_name("preview_clip.py")), str(manifest), "rest",
             str(preview_path), "--size", "96"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(preview_path) as preview:
            self.assertEqual(preview.size, (96, 80))
            self.assertEqual(preview.n_frames, 2)
            for index, color in enumerate(((255, 0, 0), (0, 128, 0))):
                preview.seek(index)
                self.assertEqual(preview.info["duration"], 150)
                frame = preview.convert("RGB")
                self.assertEqual(frame.getpixel((40, 35)), color)
                self.assertEqual(frame.getpixel((2, 2)), (53, 69, 89))

    def test_event_preview_size_requires_an_event_and_valid_size(self):
        self.spec["event_reactions"] = {"review.saved": "wave"}
        for options in [
            ("--event-preview-size", "96"),
            ("--preview-event", "review.saved", "--event-preview-size", "0"),
            ("--preview-event", "review.saved", "--event-preview-size", "1025"),
        ]:
            with self.subTest(options=options):
                result = self.run_packer(*options)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("--event-preview-size", result.stderr)
                self.assertFalse(self.output.exists())

    def test_previews_new_todo_acknowledgment(self):
        self.spec["event_reactions"] = {"todo.created": "wave"}
        result = self.run_packer("--preview-event", "todo.created", "--preview-loop", "rest")
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["event_reactions"]["todo.created"], "wave")
        with Image.open(self.output / "event-preview.gif") as preview:
            self.assertEqual(preview.n_frames, 5)

    def test_previews_directional_toolbar_events(self):
        self.spec["event_reactions"] = {"tools.opened_above": "wave", "tools.opened_below": "wave"}
        for event in self.spec["event_reactions"]:
            with self.subTest(event=event):
                self.output = self.root / event
                result = self.run_packer("--preview-event", event, "--preview-loop", "rest")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue((self.output / "event-preview.gif").is_file())

    def test_previews_pause_between_work_and_idle(self):
        self.spec["animations"]["idle"] = {"loop": True, "frame_ms": 450, "frames": ["a.png"]}
        self.spec["event_reactions"] = {"timer.paused": "wave"}
        result = self.run_packer("--preview-event", "timer.paused", "--preview-loop", "rest", "--preview-return-loop", "idle")
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(self.output / "event-preview.gif") as preview:
            self.assertEqual(preview.n_frames, 4)
            for i, ms in enumerate((150, 150, 200, 450)):
                preview.seek(i)
                self.assertEqual(preview.info["duration"], ms)

    def test_rejects_unmapped_event_or_invalid_preview_loop(self):
        self.spec["event_reactions"] = {"timer.lap": "wave"}
        for options in [
            ["--preview-return-loop", "rest"], ["--preview-event", "timer.lap", "--preview-return-loop", "wave"],
            ["--preview-event", "unknown"], ["--preview-loop", "rest"], ["--unlabeled-event-preview"],
            ["--preview-event", "timer.lap", "--preview-loop", "wave"],
        ]:
            with self.subTest(options=options):
                result = self.run_packer(*options)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.output.exists())

    def test_rejects_invalid_app_event_reactions(self):
        invalid_mappings = (
            ["wave"],
            {"": "wave"},
            {"countdown.near_end": None},
            {"countdown.near_end": "missing"},
            {"countdown.near_end": "rest"},
        )
        for index, reactions in enumerate(invalid_mappings):
            with self.subTest(reactions=reactions):
                self.output = self.root / f"invalid-events-{index}"
                self.spec["event_reactions"] = reactions
                result = self.run_packer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("event_reactions", result.stderr)
                self.assertFalse(self.output.exists())

    def test_exports_drag_loop_and_drop_reaction(self):
        self.spec["drag_animation"] = "rest"
        self.spec["drag_anchor"] = [12, 6]
        self.spec["event_reactions"] = {"pet.dropped": "wave"}
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("drag_animation"), "rest")
        self.assertEqual(manifest.get("drag_anchor"), [12, 6])
        self.assertEqual(manifest["event_reactions"], {"pet.dropped": "wave"})

    def test_previews_drag_sway_around_the_authored_grip(self):
        self.spec.update(drag_animation="rest", drag_anchor=[12, 6], drag_sway_degrees=12.5)
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["drag_sway_degrees"], 12.5)
        with Image.open(self.output / "drag-sway-preview.gif") as preview:
            self.assertGreater(preview.n_frames, 2)
            self.assertEqual(preview.info["loop"], 0)

    def test_rejects_sway_without_a_grip_or_valid_angle(self):
        self.spec["drag_animation"] = "rest"
        self.spec["drag_sway_degrees"] = 4
        result = self.run_packer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("drag_anchor", result.stderr)
        self.spec["drag_anchor"] = [12, 6]
        for value in (0, -1, 46, True, "4", None):
            with self.subTest(value=value):
                self.spec["drag_sway_degrees"] = value
                result = self.run_packer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("drag_sway_degrees", result.stderr)
                self.assertFalse(self.output.exists())

    def test_exports_gentle_placement_and_comparison_preview(self):
        self.spec["animations"]["land"] = {"loop": False, "frames": ["a.png"], "frame_ms": 90}
        self.spec.update(place_after_still_ms=400, event_reactions={"pet.placed": "wave", "pet.dropped": "land"})
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["place_after_still_ms"], 400)
        with Image.open(self.output / "placement-preview.gif") as preview:
            self.assertGreaterEqual(preview.n_frames, 2)

    def test_gentle_placement_requires_both_reactions_and_a_positive_delay(self):
        for delay, events in [(0, {}), (True, {}), (400, {"pet.placed": "wave"}), (400, {"pet.dropped": "wave"})]:
            with self.subTest(delay=delay, events=events):
                self.spec.update(place_after_still_ms=delay, event_reactions=events)
                result = self.run_packer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("place_after_still_ms", result.stderr)
                self.assertFalse(self.output.exists())

    def test_rejects_invalid_drag_loop(self):
        for index, animation in enumerate(("wave", "missing", "", None, ["rest"])):
            with self.subTest(animation=animation):
                self.output = self.root / f"invalid-drag-{index}"
                self.spec["drag_animation"] = animation
                result = self.run_packer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("drag_animation", result.stderr)
                self.assertFalse(self.output.exists())

    def test_rejects_invalid_drag_anchor(self):
        self.spec["drag_animation"] = "rest"
        for index, grip in enumerate(([-1, 6], [24, 6], [12, 20], [12], [True, 6], None)):
            with self.subTest(grip=grip):
                self.output = self.root / f"invalid-grip-{index}"
                self.spec["drag_anchor"] = grip
                result = self.run_packer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("drag_anchor", result.stderr)
                self.assertFalse(self.output.exists())

    def test_requires_drag_animation_for_drag_anchor(self):
        self.spec["drag_anchor"] = [12, 6]
        result = self.run_packer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("drag_animation", result.stderr)
        self.assertFalse(self.output.exists())

    def test_exports_idle_sleep_loop_and_delay(self):
        self.spec["idle_sleep"] = {"animation": "rest", "after_ms": 60000}
        self.spec["drag_animation"] = "rest"
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("idle_sleep"), {"animation": "rest", "after_ms": 60000})
        self.assertEqual(manifest["drag_animation"], "rest")
        self.assertFalse((self.output / "wake-preview.gif").exists())

    def test_exports_wake_animation_and_transition_preview(self):
        self.spec["animations"]["idle"] = {"loop": True, "frame_ms": 310, "frames": ["a.png"]}
        self.spec["idle_sleep"] = {"animation": "rest", "after_ms": 60000, "wake_animation": "wave"}
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["idle_sleep"], self.spec["idle_sleep"])
        with Image.open(self.output / "wake-preview.gif") as preview:
            self.assertEqual(preview.n_frames, 4)
            expected = [(150, (255, 0, 0)), (150, (0, 128, 0)), (200, (0, 0, 255)), (310, (255, 0, 0))]
            for index, (duration, color) in enumerate(expected):
                preview.seek(index)
                self.assertEqual(preview.info["duration"], duration)
                self.assertEqual(preview.convert("RGB").getpixel((124, 114)), color)

    def test_exports_greetings_in_click_order(self):
        self.spec["animations"]["idle"] = {"loop": True, "frame_ms": 300, "frames": ["a.png"]}
        self.spec["animations"]["laugh"] = {"loop": False, "frame_ms": 150, "frames": ["b.png"]}
        self.spec["greetings"] = ["wave", "laugh"]
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text())
        self.assertEqual(manifest["greetings"], ["wave", "laugh"])
        with Image.open(self.output / "greetings-preview.gif") as preview:
            self.assertEqual(preview.n_frames, 4)
            for i, duration in enumerate([400, 200, 400, 150]):
                preview.seek(i)
                self.assertEqual(preview.info["duration"], duration)

    def test_rejects_invalid_greetings(self):
        for value in (None, "wave", [], ["missing"], ["rest"], ["wave", "wave"], [False]):
            with self.subTest(greetings=value):
                self.spec["greetings"] = value
                result = self.run_packer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("greetings", result.stderr)
                self.assertFalse(self.output.exists())

    def test_exports_idle_fidget_at_its_authored_cadence(self):
        self.spec["animations"]["idle"] = {"loop": True, "frame_ms": 310, "frames": ["a.png"]}
        self.spec["idle_sleep"] = {
            "animation": "rest", "after_ms": 1000, "fidget": {"animation": "wave", "after_ms": 800},
        }
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "pet.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["idle_sleep"], self.spec["idle_sleep"])
        with Image.open(self.output / "fidget-preview.gif") as preview:
            self.assertEqual(preview.n_frames, 4)
            for index, duration in enumerate((400, 200, 150, 150)):
                preview.seek(index)
                self.assertEqual(preview.info["duration"], duration)

        self.output = self.root / "short-fidget"
        self.spec["idle_sleep"]["fidget"]["after_ms"] = 300
        result = self.run_packer()
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(self.output / "fidget-preview.gif") as preview:
            self.assertEqual(preview.n_frames, 3)
            preview.seek(2)
            self.assertEqual(preview.info["duration"], 400)

    def test_rejects_invalid_idle_sleep(self):
        cases = (
            None,
            {"animation": "missing", "after_ms": 60000},
            {"animation": "wave", "after_ms": 60000},
            {"animation": "rest", "after_ms": 0},
            {"animation": "rest", "after_ms": True},
            *({"animation": "rest", "after_ms": 1000, "fidget": fidget} for fidget in (
                None, {}, {"animation": "rest", "after_ms": 50}, {"animation": "missing", "after_ms": 50},
                {"animation": "wave", "after_ms": False}, {"animation": "wave", "after_ms": 0},
                {"animation": "wave", "after_ms": 801},
            )),
            {"animation": "rest", "after_ms": 2147483648},
            {"animation": "rest", "after_ms": 60000, "wake_animation": None},
            {"animation": "rest", "after_ms": 60000, "wake_animation": "missing"},
            {"animation": "rest", "after_ms": 60000, "wake_animation": "rest"},
        )
        for index, sleep in enumerate(cases):
            with self.subTest(sleep=sleep):
                self.output = self.root / f"invalid-sleep-{index}"
                self.spec["idle_sleep"] = sleep
                result = self.run_packer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("idle_sleep", result.stderr)
                self.assertFalse(self.output.exists())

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
