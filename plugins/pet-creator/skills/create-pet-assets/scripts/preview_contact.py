#!/usr/bin/env python3
"""Preview a sprite's marked contact points against a fixed guide."""

import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

from pack_pet import MAX_PREVIEW_SIDE, fit_frame_size, integer_pair, save_preview


def load_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object.")
    return value


def preview_contact(manifest_path: Path, review_path: Path, output: Path, size: int = 96,
                    tolerance: float = 2) -> dict:
    if output.suffix.lower() != ".gif" or output.exists() or output.is_symlink():
        raise ValueError("Choose a new .gif output file.")
    if type(size) is not int or not 1 <= size <= MAX_PREVIEW_SIDE:
        raise ValueError(f"Size must be between 1 and {MAX_PREVIEW_SIDE} pixels.")
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Tolerance must be finite and nonnegative.")

    manifest = load_json(manifest_path)
    review = load_json(review_path)
    width, height = integer_pair(manifest["frame_size"], "frame_size")
    if min(width, height) <= 0:
        raise ValueError("Frame dimensions must be positive.")
    clip = review["clip"]
    frames = manifest["animations"][clip]["frames"]
    marks = review["frames"]
    if not isinstance(marks, list) or not frames or len(marks) != len(frames):
        raise ValueError("Provide one contact entry for each exported clip frame.")
    target_x, target_y = integer_pair(review["target"], "target")
    guide = review.get("guide", "right")
    if guide not in ("left", "right", "up", "down"):
        raise ValueError("The guide must point left, right, up or down.")
    positions = [integer_pair(mark["offset"], "offset") for mark in marks]

    left = min([target_x, *(x for x, _ in positions)])
    top = min([target_y, *(y for _, y in positions)])
    right = max([target_x + 1, *(x + width for x, _ in positions)])
    bottom = max([target_y + 1, *(y + height for _, y in positions)])
    scale = size / max(width, height)
    if max(right - left, bottom - top) > 2048 / scale:
        raise ValueError("Contact placements exceed the preview canvas.")
    canvas = (math.ceil((right - left) * scale) + 10, math.ceil((bottom - top) * scale) + 10)

    def project(x: int, y: int) -> tuple[int, int]:
        return 5 + round((x - left) * scale), 5 + round((y - top) * scale)

    target = project(target_x, target_y)
    guide_end = {"left": (0, target[1]), "right": (canvas[0] - 1, target[1]),
                 "up": (target[0], 0), "down": (target[0], canvas[1] - 1)}[guide]
    cell_size = fit_frame_size(width, height, size)
    rendered, durations, report = [], [], []
    with Image.open(manifest_path.parent / manifest["sprite_sheet"]) as source:
        atlas = source.convert("RGBA")
        for index, (frame, mark, (dx, dy)) in enumerate(zip(frames, marks, positions), 1):
            x, y = frame["x"], frame["y"]
            duration = frame["duration_ms"]
            if type(x) is not int or type(y) is not int or not (
                0 <= x <= atlas.width - width and 0 <= y <= atlas.height - height
            ) or type(duration) is not int or not 10 <= duration <= 60000:
                raise ValueError(f"Frame {index} has invalid atlas coordinates or duration.")
            cell = atlas.crop((x, y, x + width, y + height))
            mark_info = None
            if mark["landmark"] is not None:
                lx, ly = integer_pair(mark["landmark"], "landmark")
                if not (0 <= lx < width and 0 <= ly < height):
                    raise ValueError(f"Frame {index} has a landmark outside its cell.")
                painted = cell.getpixel((lx, ly))[3] >= 128
                drift = math.hypot(dx + lx - target_x, dy + ly - target_y)
                mark_info = {"frame": index, "drift_px": round(drift, 3), "painted": painted,
                             "within_tolerance": painted and drift <= tolerance}
                report.append(mark_info)
            scene = Image.new("RGB", canvas, "#253445")
            ImageDraw.Draw(scene).line([target, guide_end], fill="#77CFC3", width=1)
            cell = cell.resize(cell_size, Image.Resampling.LANCZOS)
            scene.paste(cell, project(dx, dy), cell)
            draw = ImageDraw.Draw(scene)
            tx, ty = target
            draw.rectangle((tx - 2, ty - 2, tx + 2, ty + 2), outline="white")
            if mark_info:
                mx, my = project(dx + lx, dy + ly)
                color = "#7FF0A8" if mark_info["within_tolerance"] else "#FF7777"
                draw.line([target, (mx, my)], fill=color)
                draw.point((mx, my), fill=color)
            rendered.append(scene)
            durations.append(duration)
    if not report:
        raise ValueError("Mark at least one frame with a contact landmark.")
    save_preview(output, rendered, durations)
    return {"clip": clip, "tolerance_px": tolerance, "contacts": report,
            "ok": all(mark["within_tolerance"] for mark in report)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Exported pet.json")
    parser.add_argument("review", type=Path, help="Contact placement and landmark JSON")
    parser.add_argument("output", type=Path, help="New .gif file")
    parser.add_argument("--size", type=int, default=96, help="Longest sprite side in display pixels")
    parser.add_argument("--tolerance", type=float, default=2, help="Allowed contact drift in source pixels")
    args = parser.parse_args()
    try:
        report = preview_contact(args.manifest, args.review, args.output, args.size, args.tolerance)
    except (OSError, ValueError, TypeError, KeyError, Image.DecompressionBombError) as error:
        parser.exit(1, f"Pet contact preview error: {error}\n")
    print(json.dumps(report, indent=2))
    if not report["ok"]:
        parser.exit(1)


if __name__ == "__main__":
    main()
