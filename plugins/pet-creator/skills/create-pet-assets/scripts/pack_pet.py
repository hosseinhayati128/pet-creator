"""Pack aligned PNG frames into a sprite sheet, manifest, and motion preview."""

import argparse
import base64
import json
import math
import random
import tempfile
from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageDraw

from contact_sheet import save_contact_sheet


# These limits keep the comparison under seven megapixels, including labels and gaps.
MAX_PREVIEW_SIZES = 6
MAX_PREVIEW_SIDE = 1024


def integer_pair(value: object, label: str) -> tuple[int, int]:
    if not isinstance(value, list) or len(value) != 2 or any(type(n) is not int for n in value):
        raise ValueError(f"{label} must be a pair of integers.")
    return value[0], value[1]


def read_frame(path: Path, size: tuple[int, int]) -> Image.Image:
    with Image.open(path) as source:
        if source.format != "PNG" or getattr(source, "n_frames", 1) != 1:
            raise ValueError(f"{path.name} must be a single PNG frame.")
        if source.size != size:
            raise ValueError(f"{path.name} has size {source.size}, expected {size}.")
        frame = source.convert("RGBA")
    bounds = frame.getchannel("A").getbbox()
    if bounds is None:
        raise ValueError(f"{path.name} is fully transparent.")
    left, top, right, bottom = bounds
    if left == 0 or top == 0 or right == size[0] or bottom == size[1]:
        raise ValueError(f"{path.name} touches the frame edge. Leave a transparent margin.")
    return frame


PREVIEW_SCENE_HEIGHT = 224  # The caption occupies the strip below the scene.


def make_preview(frame: Image.Image, label: str) -> Image.Image:
    tile = Image.new("RGBA", (248, PREVIEW_SCENE_HEIGHT + 24), "#24303D")
    drawing = ImageDraw.Draw(tile)
    drawing.rounded_rectangle((8, 8, 239, 219), radius=12, fill="#354559")
    scaled = frame.copy()
    scaled.thumbnail((208, 194), Image.Resampling.LANCZOS)
    tile.alpha_composite(scaled, ((248 - scaled.width) // 2, 114 - scaled.height // 2))
    drawing.text((124, 233), label[:32], anchor="mm", fill="#F4F1E9")
    return tile.convert("RGB")


def save_preview(path: Path, frames: list[Image.Image], durations: list[int]) -> None:
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        disposal=2,
        optimize=False,
    )


def fit_frame_size(width: int, height: int, longest_side: int) -> tuple[int, int]:
    original_size = max(width, height)
    return max(1, round(width * longest_side / original_size)), max(1, round(height * longest_side / original_size))


def save_event_preview_at_size(path: Path, atlas: Image.Image, manifest: dict,
                               sequence: Sequence[str], size: int) -> None:
    width, height = manifest["frame_size"]
    display_size = fit_frame_size(width, height, size)
    resampling = Image.Resampling.LANCZOS if size < max(width, height) else Image.Resampling.NEAREST
    frames, durations = [], []
    for name in sequence:
        for frame in manifest["animations"][name]["frames"]:
            x, y = frame["x"], frame["y"]
            cell = atlas.crop((x, y, x + width, y + height)).resize(display_size, resampling)
            scene = Image.new("RGB", display_size, "#354559")
            scene.paste(cell, mask=cell.getchannel("A"))
            frames.append(scene)
            durations.append(frame["duration_ms"])
    save_preview(path, frames, durations)


def save_size_preview(path: Path, frame: Image.Image, sizes: Sequence[int]) -> None:
    longest_side = max(frame.size)
    dimensions = [fit_frame_size(*frame.size, size) for size in sizes]
    gap = 12
    label_height = 24
    check_size = 8
    tile_widths = [max(96, width) for width, _ in dimensions]
    display_height = max(height for _, height in dimensions)
    sheet_width = sum(tile_widths) + gap * (len(tile_widths) + 1)
    sheet_height = display_height + label_height + gap * 2
    sheet = Image.new("RGBA", (sheet_width, sheet_height), "#24303D")
    drawing = ImageDraw.Draw(sheet)
    tile_x = gap
    for (width, height), tile_width in zip(dimensions, tile_widths, strict=True):
        left = tile_x + (tile_width - width) // 2
        top = gap + (display_height - height) // 2
        right, bottom = left + width, top + height
        drawing.rectangle((left, top, right - 1, bottom - 1), fill="#435263")
        for row, y in enumerate(range(top, bottom, check_size)):
            offset = 0 if row % 2 else check_size
            for x in range(left + offset, right, check_size * 2):
                drawing.rectangle(
                    (x, y, min(x + check_size, right) - 1, min(y + check_size, bottom) - 1),
                    fill="#526479",
                )

        scaled = frame
        if (width, height) != frame.size:
            resample = (
                Image.Resampling.LANCZOS
                if max(width, height) < longest_side
                else Image.Resampling.NEAREST
            )
            scaled = frame.resize((width, height), resample)
        sheet.alpha_composite(scaled, (left, top))
        drawing.text(
            (tile_x + tile_width // 2, gap + display_height + label_height // 2),
            f"{width} x {height} px",
            anchor="mm",
            fill="#F4F1E9",
            font_size=14,
        )
        tile_x += tile_width + gap
    sheet.convert("RGB").save(path)


def save_drag_sway_preview(path: Path, frame: Image.Image, grip: tuple[int, int], degrees: float) -> None:
    width, height = frame.size
    frame.thumbnail((208, 194), Image.Resampling.LANCZOS)
    pivot = (grip[0] * frame.width / width, grip[1] * frame.height / height)
    samples = 24
    poses = []
    for index in range(samples):
        angle = degrees * math.sin(2 * math.pi * index / samples)
        tilted = frame.rotate(-angle, resample=Image.Resampling.BICUBIC, center=pivot)
        poses.append(make_preview(tilted, "Drag sway"))
    save_preview(path, poses, [50] * samples)


def save_interactive_preview(path: Path, manifest: dict, sprite_sheet: Path) -> None:
    atlas = base64.b64encode(sprite_sheet.read_bytes()).decode("ascii")
    # Escape markup delimiters before embedding arbitrary names in a script element.
    payload = json.dumps({"manifest": manifest, "atlas": f"data:image/png;base64,{atlas}"})
    payload = payload.replace("<", "\\u003c")
    template = Path(__file__).with_name("interactive_preview.html").read_text(encoding="utf-8")
    path.write_text(template.replace("<!-- PET_PACK -->", payload, 1), encoding="utf-8")


def pack_pet(
    source: Path, destination: Path, preview_sizes: Sequence[int] = (),
    *, preview_event: str | None = None, preview_loop: str | None = None, preview_return_loop: str | None = None,
    interactive_preview: bool = False, contact_sheet: bool = False, unlabeled_event_preview: bool = False,
    event_preview_size: int | None = None,
) -> None:
    if unlabeled_event_preview and preview_event is None:
        raise ValueError("--unlabeled-event-preview requires --preview-event.")
    if event_preview_size is not None:
        if preview_event is None:
            raise ValueError("--event-preview-size requires --preview-event.")
        if type(event_preview_size) is not int or not 1 <= event_preview_size <= MAX_PREVIEW_SIDE:
            raise ValueError(f"--event-preview-size must be an integer from 1 to {MAX_PREVIEW_SIDE} pixels.")
    if destination.exists() or destination.is_symlink():
        raise ValueError(f"Output already exists: {destination}")
    if len(preview_sizes) > MAX_PREVIEW_SIZES or any(
        type(size) is not int or not 1 <= size <= MAX_PREVIEW_SIDE for size in preview_sizes
    ):
        raise ValueError(
            f"--preview-sizes accepts up to {MAX_PREVIEW_SIZES} integer sizes "
            f"from 1 to {MAX_PREVIEW_SIDE} pixels."
        )
    spec = json.loads(source.read_text(encoding="utf-8-sig"))
    if not isinstance(spec, dict):
        raise ValueError("The source must contain a JSON object.")
    name = spec.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Set a nonempty name.")
    width, height = integer_pair(spec.get("frame_size"), "frame_size")
    x, y = integer_pair(spec.get("anchor"), "anchor")
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError("The anchor must be inside the frame.")

    animations = spec.get("animations")
    if not isinstance(animations, dict) or not animations:
        raise ValueError("Provide at least one named animation.")
    for label, clip in animations.items():
        if not label.strip() or not isinstance(clip, dict):
            raise ValueError("Each animation needs a name and a JSON object.")
        frames, duration = clip.get("frames"), clip.get("frame_ms")
        if not isinstance(frames, list) or not frames or not all(
            isinstance(path, str) and path.strip() for path in frames
        ):
            raise ValueError(f"{label} needs a list of PNG frame paths.")
        durations = duration if isinstance(duration, list) else [duration] * len(frames)
        if len(durations) != len(frames):
            raise ValueError(f"{label} frame_ms must have one duration per frame.")
        if any(type(value) is not int or not 10 <= value <= 60_000 for value in durations):
            raise ValueError(f"{label} frame_ms values must be integers from 10 to 60000.")
        clip["frame_ms"] = durations
        if type(clip.get("loop")) is not bool:
            raise ValueError(f"{label} loop must be true or false.")

    rotations = spec.get("activity_rotations", {})
    if not isinstance(rotations, dict):
        raise ValueError("activity_rotations must map looping animations to rotation settings.")
    for state, settings in rotations.items():
        if not animations.get(state, {}).get("loop") or not isinstance(settings, dict):
            raise ValueError("An activity rotation needs a looping base animation.")
        regular, rare = settings.get("clips"), settings.get("rare")
        if not isinstance(regular, list) or not regular or not isinstance(rare, list):
            raise ValueError("Provide a nonempty clips list and a rare list.")
        names = regular + rare
        if any(not isinstance(n, str) or n not in animations or animations[n]["loop"] for n in names):
            raise ValueError("Each diversion must name a one-shot animation.")
        if len(set(names)) != len(names):
            raise ValueError("Each diversion must occur once per rotation.")
        for key in ("first_ms", "interval_ms"):
            low, high = integer_pair(settings.get(key), key)
            if not 0 < low <= high <= 2147483647:
                raise ValueError(f"{key} needs an ordered positive millisecond range.")
        if type(settings.get("rare_interval_ms")) is not int or not 0 < settings["rare_interval_ms"] <= 2147483647:
            raise ValueError("rare_interval_ms must be a positive millisecond interval.")

    drag_animation = spec.get("drag_animation")
    if "drag_animation" in spec:
        if not isinstance(drag_animation, str) or drag_animation not in animations:
            raise ValueError("drag_animation must name an existing animation.")
        if not animations[drag_animation]["loop"]:
            raise ValueError("drag_animation must use a looping animation.")

    drag_anchor = None
    if "drag_anchor" in spec:
        if drag_animation is None:
            raise ValueError("drag_anchor requires a drag_animation.")
        drag_anchor = integer_pair(spec["drag_anchor"], "drag_anchor")
        grip_x, grip_y = drag_anchor
        if not (0 <= grip_x < width and 0 <= grip_y < height):
            raise ValueError("drag_anchor must be inside the frame.")

    sway = spec.get("drag_sway_degrees")
    if "drag_sway_degrees" in spec:
        if drag_anchor is None:
            raise ValueError("drag_sway_degrees requires a drag_anchor on the held animation.")
        if type(sway) not in (int, float) or not 0 < sway <= 45:
            raise ValueError("drag_sway_degrees must be a number greater than 0 and at most 45.")

    idle_sleep = spec.get("idle_sleep")
    if "idle_sleep" in spec:
        if not isinstance(idle_sleep, dict):
            raise ValueError("idle_sleep must be an object with an animation and after_ms.")
        animation = idle_sleep.get("animation")
        if not isinstance(animation, str) or animation not in animations or not animations[animation]["loop"]:
            raise ValueError("idle_sleep must name an existing looping animation.")
        delay = idle_sleep.get("after_ms")
        if type(delay) is not int or not 1 <= delay <= 2_147_483_647:
            raise ValueError("idle_sleep after_ms must be a positive 32-bit integer.")
        wake = idle_sleep.get("wake_animation")
        if "wake_animation" in idle_sleep:
            if not isinstance(wake, str) or wake not in animations or animations[wake]["loop"]:
                raise ValueError("idle_sleep wake_animation must name an existing non-looping animation.")
        fidget = idle_sleep.get("fidget")
        if "fidget" in idle_sleep:
            if not isinstance(fidget, dict):
                raise ValueError("idle_sleep fidget must contain an animation and after_ms.")
            fidget_name, start = fidget.get("animation"), fidget.get("after_ms")
            if not isinstance(fidget_name, str) or fidget_name not in animations or animations[fidget_name]["loop"]:
                raise ValueError("idle_sleep fidget must name an existing non-looping animation.")
            duration = sum(animations[fidget_name]["frame_ms"])
            if type(start) is not int or start <= 0 or start + duration > delay:
                raise ValueError("idle_sleep fidget after_ms must be positive and allow the clip to finish before sleep.")
        idle_sleep = {"animation": animation, "after_ms": delay}
        if fidget is not None:
            idle_sleep["fidget"] = {"animation": fidget_name, "after_ms": start}
        if wake is not None:
            idle_sleep["wake_animation"] = wake

    greetings = spec.get("greetings")
    if "greetings" in spec:
        if not isinstance(greetings, list) or not greetings or any(
            not isinstance(name, str) or name not in animations or animations[name]["loop"]
            for name in greetings
        ):
            raise ValueError("greetings must list existing non-looping animations in click order.")
        if len(set(greetings)) != len(greetings):
            raise ValueError("greetings must contain distinct animations.")

    event_reactions = spec.get("event_reactions", {})
    if not isinstance(event_reactions, dict):
        raise ValueError("event_reactions must map app events to animation names in a JSON object.")
    for event, animation in event_reactions.items():
        if not event.strip() or event != event.strip():
            raise ValueError("event_reactions needs nonempty event names without surrounding whitespace.")
        if not isinstance(animation, str) or animation not in animations:
            raise ValueError(f"event_reactions entry {event!r} must name an existing animation.")
        if animations[animation]["loop"]:
            raise ValueError(f"event_reactions entry {event!r} must use a non-looping animation.")

    if preview_event is not None and preview_event not in event_reactions:
        raise ValueError("--preview-event must name a mapped event in event_reactions.")
    if preview_loop is not None:
        if preview_event is None:
            raise ValueError("--preview-loop requires --preview-event.")
        if preview_loop not in animations or not animations[preview_loop]["loop"]:
            raise ValueError("--preview-loop must name an existing looping animation.")

    if preview_return_loop is not None:
        if preview_event is None or not animations.get(preview_return_loop, {}).get("loop"):
            raise ValueError("--preview-return-loop requires a mapped event and a looping return animation.")

    place_delay = spec.get("place_after_still_ms")
    if "place_after_still_ms" in spec:
        if type(place_delay) is not int or not 1 <= place_delay <= 2_147_483_647:
            raise ValueError("place_after_still_ms must be a positive 32-bit integer.")
        if not all(event in event_reactions for event in ("pet.placed", "pet.dropped")):
            raise ValueError("place_after_still_ms requires both pet.placed and pet.dropped reactions.")

    look_directions = spec.get("look_directions", [])
    if (
        not isinstance(look_directions, list)
        or len(look_directions) not in (0, 4, 8, 16)
        or not all(isinstance(path, str) and path.strip() for path in look_directions)
    ):
        raise ValueError("look_directions must contain 4, 8, or 16 PNG paths in clockwise order from up.")

    animation_columns = max(len(clip["frames"]) for clip in animations.values())
    columns = max(animation_columns, len(look_directions))
    rows = len(animations) + (1 if look_directions else 0)
    atlas_size = (columns * width, rows * height)
    if max(atlas_size) > 8192 or atlas_size[0] * atlas_size[1] > 16_777_216:
        raise ValueError("The atlas exceeds 8192 pixels per side or 16 megapixels.")
    manifest = {
        "version": 1,
        "name": name,
        "sprite_sheet": "sprites.png",
        "frame_size": [width, height],
        "anchor": [x, y],
        "animations": {},
    }
    atlas = Image.new("RGBA", atlas_size)
    preview_frames = []
    preview_durations = []
    clip_spans = {}
    for row, (label, clip) in enumerate(animations.items()):
        frames = []
        preview_start = len(preview_frames)
        for column, (filename, duration) in enumerate(zip(clip["frames"], clip["frame_ms"], strict=True)):
            frame = read_frame(source.parent / filename, (width, height))
            left, top = column * width, row * height
            atlas.paste(frame, (left, top))
            frames.append({"x": left, "y": top, "duration_ms": duration})
            preview_frames.append(make_preview(frame, label))
            preview_durations.append(duration)
        manifest["animations"][label] = {"loop": clip["loop"], "frames": frames}
        clip_spans[label] = slice(preview_start, len(preview_frames))

    if look_directions:
        poses = []
        top = len(animations) * height
        for column, filename in enumerate(look_directions):
            frame = read_frame(source.parent / filename, (width, height))
            left = column * width
            degrees = 360 * column / len(look_directions)
            atlas.paste(frame, (left, top))
            poses.append({"degrees": degrees, "x": left, "y": top})
            preview_frames.append(make_preview(frame, f"Look {degrees:g}°"))
            preview_durations.append(180)
        manifest["look_directions"] = poses

    if rotations:
        manifest["activity_rotations"] = rotations
    if place_delay is not None:
        manifest["place_after_still_ms"] = place_delay
    if greetings:
        manifest["greetings"] = greetings
    if event_reactions:
        manifest["event_reactions"] = event_reactions

    if drag_animation is not None:
        manifest["drag_animation"] = drag_animation
    if drag_anchor is not None:
        manifest["drag_anchor"] = drag_anchor
    if sway is not None:
        manifest["drag_sway_degrees"] = sway
    if idle_sleep is not None:
        manifest["idle_sleep"] = idle_sleep

    with tempfile.TemporaryDirectory(prefix=".pet-pack-", dir=destination.parent) as temp:
        pack = Path(temp) / "pack"
        pack.mkdir()
        atlas.save(pack / "sprites.png")
        (pack / "pet.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        save_preview(pack / "preview.gif", preview_frames, preview_durations)
        for index, (state, settings) in enumerate(rotations.items(), start=1):
            frames, durations = [], []
            order = list(settings["clips"])
            random.Random(0).shuffle(order)
            side = preview_sizes[0] if preview_sizes else 96
            for label in order + settings["rare"]:
                for name in (state, label, state):
                    for pose in manifest["animations"][name]["frames"]:
                        x, y = pose["x"], pose["y"]
                        cell = atlas.crop((x, y, x + width, y + height))
                        cell.thumbnail((side, side), Image.Resampling.LANCZOS)
                        scene = Image.new("RGB", (side, side), "#354559")
                        scene.paste(cell, ((side - cell.width) // 2, (side - cell.height) // 2), cell)
                        frames.append(scene)
                        durations.append(pose["duration_ms"])
            save_preview(pack / f"rotation-{index}-preview.gif", frames, durations)
        if interactive_preview:
            save_interactive_preview(pack / "preview.html", manifest, pack / "sprites.png")
        if contact_sheet:
            save_contact_sheet(pack / "contact-sheet.png", manifest, atlas)
        if greetings:
            frames = []
            durations = []
            for name in greetings:
                if animations.get("idle", {}).get("loop"):
                    frames.append(preview_frames[clip_spans["idle"].start])
                    durations.append(400)
                span = clip_spans[name]
                frames.extend(preview_frames[span])
                durations.extend(preview_durations[span])
            save_preview(pack / "greetings-preview.gif", frames, durations)
        if preview_event is not None:
            sequence = [event_reactions[preview_event]]
            if preview_loop is not None:
                sequence.insert(0, preview_loop)
            return_loop = preview_return_loop or preview_loop
            if return_loop is not None:
                sequence.append(return_loop)
            frames = []
            durations = []
            for label in sequence:
                span = clip_spans[label]
                frames.extend(preview_frames[span])
                durations.extend(preview_durations[span])
            save_preview(pack / "event-preview.gif", frames, durations)
            if unlabeled_event_preview:
                scenes = [frame.crop((0, 0, frame.width, PREVIEW_SCENE_HEIGHT)) for frame in frames]
                save_preview(pack / "event-preview-unlabeled.gif", scenes, durations)
            if event_preview_size is not None:
                save_event_preview_at_size(pack / "event-preview-at-size.gif", atlas, manifest, sequence, event_preview_size)
        if sway is not None:
            first = manifest["animations"][drag_animation]["frames"][0]
            left, top = first["x"], first["y"]
            held = atlas.crop((left, top, left + width, top + height))
            save_drag_sway_preview(pack / "drag-sway-preview.gif", held, drag_anchor, sway)
        if place_delay is not None:
            frames = []
            durations = []
            for event in ("pet.placed", "pet.dropped"):
                landing = clip_spans[event_reactions[event]]
                if drag_animation is not None:
                    held = clip_spans[drag_animation].start
                    frames.append(preview_frames[held])
                    durations.append(450)
                frames.extend(preview_frames[landing])
                durations.extend(preview_durations[landing])
                frames.append(preview_frames[landing.stop - 1])
                durations.append(400)
            save_preview(pack / "placement-preview.gif", frames, durations)
        if preview_sizes:
            label = "idle" if "idle" in animations else next(
                (label for label, clip in animations.items() if clip["loop"]),
                next(iter(animations)),
            )
            first_frame = manifest["animations"][label]["frames"][0]
            left, top = first_frame["x"], first_frame["y"]
            frame = atlas.crop((left, top, left + width, top + height))
            save_size_preview(pack / "size-preview.png", frame, preview_sizes)
        if idle_sleep is not None and "fidget" in idle_sleep:
            span = clip_spans[idle_sleep["fidget"]["animation"]]
            frames = preview_frames[span]
            durations = preview_durations[span]
            ends_at_sleep = idle_sleep["fidget"]["after_ms"] + sum(durations) == idle_sleep["after_ms"]
            if animations.get("idle", {}).get("loop"):
                idle_frame = preview_frames[clip_spans["idle"].start]
                frames = [idle_frame, *frames]
                durations = [400, *durations]
                if not ends_at_sleep:
                    frames.append(idle_frame)
                    durations.append(400)
            if ends_at_sleep:
                sleep_span = clip_spans[idle_sleep["animation"]]
                frames.extend(preview_frames[sleep_span])
                durations.extend(preview_durations[sleep_span])
            save_preview(pack / "fidget-preview.gif", frames, durations)
        if idle_sleep is not None and "wake_animation" in idle_sleep:
            sequence = [idle_sleep["animation"], idle_sleep["wake_animation"]]
            if "idle" not in sequence and animations.get("idle", {}).get("loop"):
                sequence.append("idle")
            wake_frames = []
            wake_durations = []
            for label in sequence:
                span = clip_spans[label]
                wake_frames.extend(preview_frames[span])
                wake_durations.extend(preview_durations[span])
            save_preview(pack / "wake-preview.gif", wake_frames, wake_durations)
        pack.rename(destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Source JSON with the aligned PNG frame paths")
    parser.add_argument("destination", type=Path, help="New output directory under an existing parent")
    parser.add_argument(
        "--preview-sizes", type=int, nargs="+", default=(), metavar="PX",
        help=(
            f"Write size-preview.png for up to {MAX_PREVIEW_SIZES} longest sides "
            f"from 1 to {MAX_PREVIEW_SIDE} pixels"
        ),
    )
    parser.add_argument("--preview-event", metavar="EVENT", help="Write event-preview.gif for a mapped event")
    parser.add_argument("--unlabeled-event-preview", action="store_true",
                        help="Also write the event preview without clip captions for a gesture recognition check")
    parser.add_argument("--event-preview-size", type=int, metavar="PX",
                        help="Write event-preview-at-size.gif with the specified longest side in pixels")
    parser.add_argument("--preview-loop", metavar="LOOP", help="Play one cycle of this loop before and after the event")
    parser.add_argument("--preview-return-loop", metavar="LOOP", help="Choose the loop played after the event")
    parser.add_argument("--interactive-preview", action="store_true", help="Write a standalone, clickable preview.html")
    parser.add_argument("--contact-sheet", action="store_true", help="Write a PNG review sheet of all exported frames")
    args = parser.parse_args()
    try:
        pack_pet(args.source, args.destination, args.preview_sizes,
                 preview_event=args.preview_event, preview_loop=args.preview_loop, preview_return_loop=args.preview_return_loop,
                 interactive_preview=args.interactive_preview, contact_sheet=args.contact_sheet,
                 unlabeled_event_preview=args.unlabeled_event_preview, event_preview_size=args.event_preview_size)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        parser.exit(1, f"Pet pack error: {error}\n")
    print(f"Exported pet.json, sprites.png, and preview.gif to {args.destination}")
    if args.interactive_preview:
        print(f"Exported preview.html to {args.destination}")
    if args.contact_sheet:
        print(f"Exported contact-sheet.png to {args.destination}")
    if args.unlabeled_event_preview:
        print(f"Exported event-preview-unlabeled.gif to {args.destination}")
    if args.event_preview_size is not None:
        print(f"Exported event-preview-at-size.gif to {args.destination}")
    if args.preview_event is not None:
        print(f"Exported event-preview.gif to {args.destination}")
    if args.preview_sizes:
        print(f"Exported size-preview.png to {args.destination}")


if __name__ == "__main__":
    main()
