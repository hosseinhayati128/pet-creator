#!/usr/bin/env python3
"""Compare a directional turn entered on each of two gait contacts."""

import argparse
import json
from bisect import bisect_right
from itertools import accumulate
from pathlib import Path

from PIL import Image, ImageDraw

from pack_pet import MAX_PREVIEW_SIDE, fit_frame_size, integer_pair, save_preview
from preview_clip import checked_frames


def rotated(frames, first):
    return frames[first:] + frames[:first]


def turn_sequence(incoming, turn, outgoing, entry, exit_frame):
    if not 0 <= entry < len(incoming) or not 0 <= exit_frame < len(outgoing):
        raise ValueError("Contact and exit indices must refer to existing gait frames (zero-based).")
    return rotated(incoming, entry + 1) + turn + rotated(outgoing, exit_frame)


def preview_turn(manifest_path, output, incoming, outgoing, turns, contacts, exits, size):
    if output.suffix.lower() != ".gif" or output.exists() or output.is_symlink():
        raise ValueError("Choose a new .gif output file.")
    if not 1 <= size <= MAX_PREVIEW_SIDE or contacts[0] == contacts[1]:
        raise ValueError(f"Choose two distinct incoming contacts and a size from 1 to {MAX_PREVIEW_SIDE}.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    width, height = integer_pair(manifest["frame_size"], "frame_size")
    if min(width, height) < 1:
        raise ValueError("Frame dimensions must be positive.")
    display = fit_frame_size(width, height, size)
    column = max(display[0] + 8, 84)
    tiles = {}
    with Image.open(manifest_path.parent / manifest["sprite_sheet"]) as atlas:
        clips = {name: checked_frames(manifest, name, atlas.size) for name in {incoming, outgoing, *turns}}
        lanes = [turn_sequence(clips[incoming], clips[turn], clips[outgoing], contact, exit_frame)
                 for turn, contact, exit_frame in zip(turns, contacts, exits, strict=True)]
        for clip in clips.values():
            for frame in clip:
                pos = (frame["x"], frame["y"])
                if pos not in tiles:
                    tile = atlas.crop((*pos, pos[0] + width, pos[1] + height)).convert("RGBA")
                    tiles[pos] = tile.resize(display, Image.Resampling.LANCZOS)

    # Use one clock. Unequal exposures or turn lengths must not speed up the other row.
    # Round cumulative times to GIF centiseconds so fractional remainders do not accumulate.
    ends = [[(ms + 5) // 10 for ms in accumulate(f["duration_ms"] for f in lane)] for lane in lanes]
    ticks = sorted({0, *ends[0], *ends[1]})
    rendered, durations = [], []
    for now, later in zip(ticks, ticks[1:]):
        scene = Image.new("RGB", (column * 2, display[1] + 22), "#354559")
        draw = ImageDraw.Draw(scene)
        for lane, frames in enumerate(lanes):
            index = min(bisect_right(ends[lane], now), len(frames) - 1)
            frame = frames[index]
            art = tiles[frame["x"], frame["y"]]
            left = lane * column + (column - display[0]) // 2
            scene.paste(art, (left, 0), art)
            draw.text((lane * column + column // 2, display[1] + 10),
                      f"Contact {contacts[lane]}", anchor="mm", fill="#f3f1ea")
        rendered.append(scene)
        durations.append((later - now) * 10)
    save_preview(output, rendered, durations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path, help="New comparison GIF")
    parser.add_argument("--incoming", required=True, help="Run clip before the reversal")
    parser.add_argument("--outgoing", required=True, help="Run clip after the reversal")
    parser.add_argument("--turns", nargs=2, required=True, metavar=("TURN_A", "TURN_B"))
    parser.add_argument("--contacts", nargs=2, type=int, required=True, metavar=("FRAME_A", "FRAME_B"),
                        help="Last incoming frame on each side of the comparison (zero-based)")
    parser.add_argument("--exit-frames", nargs=2, type=int, default=(0, 0), metavar=("FRAME_A", "FRAME_B"),
                        help="First outgoing frame for each turn (default: 0 0)")
    parser.add_argument("--size", type=int, default=96, help="Longest sprite side at display size")
    args = parser.parse_args()
    try:
        preview_turn(args.manifest, args.output, args.incoming, args.outgoing, args.turns,
                     args.contacts, args.exit_frames, args.size)
    except (OSError, ValueError, TypeError, KeyError, Image.DecompressionBombError) as error:
        parser.exit(1, f"Pet turn preview error: {error}\n")
    print(f"Exported turn comparison to {args.output}")


if __name__ == "__main__":
    main()
