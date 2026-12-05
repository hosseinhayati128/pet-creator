#!/usr/bin/env python3
"""Export one named animation from an existing pet pack as a GIF."""

import argparse
import json
from pathlib import Path

from PIL import Image

from pack_pet import MAX_PREVIEW_SIDE, integer_pair, save_atlas_preview


def checked_frames(manifest, name, sheet_size):
    width, height = integer_pair(manifest["frame_size"], "frame_size")
    clips = manifest["animations"]
    if name not in clips:
        raise ValueError(f"No animation named {name!r}. Available clips: {', '.join(clips)}")
    frames = clips[name]["frames"]
    if not frames:
        raise ValueError(f"The animation {name!r} has no frames.")

    for frame in frames:
        x, y = frame["x"], frame["y"]
        duration = frame["duration_ms"]
        if type(x) is not int or type(y) is not int or not (
            0 <= x <= sheet_size[0] - width and 0 <= y <= sheet_size[1] - height
        ):
            raise ValueError(f"The animation {name!r} has a frame outside the sprite sheet.")
        if type(duration) is not int or not 10 <= duration <= 60_000:
            raise ValueError(f"The animation {name!r} has a frame duration outside 10 to 60000 ms.")
    return frames


def preview_clip(manifest_path: Path, name: str, output: Path, size: int | None = None) -> None:
    if output.suffix.lower() != ".gif":
        raise ValueError("The output must have a .gif extension.")
    if output.exists() or output.is_symlink():
        raise ValueError(f"Output already exists: {output}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    width, height = integer_pair(manifest["frame_size"], "frame_size")
    if min(width, height) < 1:
        raise ValueError("frame_size must contain two positive dimensions.")
    display_size = max(width, height) if size is None else size
    if type(display_size) is not int or not 1 <= display_size <= MAX_PREVIEW_SIDE:
        raise ValueError(f"Use --size to choose a longest side from 1 to {MAX_PREVIEW_SIDE} pixels.")

    with Image.open(manifest_path.parent / manifest["sprite_sheet"]) as source:
        checked_frames(manifest, name, source.size)
        save_atlas_preview(output, source.convert("RGBA"), manifest, [name], display_size)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Path to the exported pet.json")
    parser.add_argument("clip", help="Animation name in the manifest")
    parser.add_argument("output", type=Path, help="Path to the new GIF")
    parser.add_argument("--size", type=int, metavar="PX", help="Longest side in pixels")
    args = parser.parse_args()
    try:
        preview_clip(args.manifest, args.clip, args.output, args.size)
    except (OSError, ValueError, TypeError, KeyError, Image.DecompressionBombError) as error:
        parser.exit(1, f"Pet preview error: {error}\n")
    print(f"Exported {args.clip!r} to {args.output}")


if __name__ == "__main__":
    main()
