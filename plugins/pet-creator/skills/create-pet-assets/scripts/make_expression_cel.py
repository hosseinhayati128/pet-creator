"""Apply a registered expression drawing inside a mask on an existing pet pose."""

import argparse
from pathlib import Path

from PIL import Image, ImageChops


def load_png(path: Path) -> Image.Image:
    with Image.open(path) as image:
        if image.format != "PNG" or image.n_frames != 1:
            raise ValueError(f"{path.name} must be a single PNG frame.")
        return image.convert("RGBA")


def make_expression_cel(pose_path: Path, drawing_path: Path, mask_path: Path, output: Path) -> None:
    pose = load_png(pose_path)
    drawing = load_png(drawing_path)
    mask = load_png(mask_path)
    if pose.size != drawing.size or pose.size != mask.size:
        raise ValueError("The pose, expression drawing, and mask must have the same canvas size.")

    coverage = ImageChops.multiply(mask.convert("L"), mask.getchannel("A"))
    coverage = ImageChops.multiply(coverage, drawing.getchannel("A"))
    pose_alpha = pose.getchannel("A")
    coverage = ImageChops.multiply(coverage, pose_alpha.point(lambda a: 255 if a else 0))
    original = pose.convert("RGB")
    result = Image.composite(drawing.convert("RGB"), original, coverage)
    if ImageChops.difference(original, result).getbbox() is None:
        raise ValueError("No visible pixels changed. Check the drawing and its mask.")
    result.putalpha(pose_alpha)

    stream = output.open("xb")
    try:
        with stream:
            result.save(stream, format="PNG")
    except OSError:
        output.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pose", type=Path, help="Original pose PNG")
    parser.add_argument("drawing", type=Path, help="New expression PNG aligned over the pose")
    parser.add_argument("mask", type=Path, help="White reveals the drawing, black protects the pose")
    parser.add_argument("output", type=Path, help="New PNG for the finished animation cel")
    args = parser.parse_args()
    try:
        make_expression_cel(args.pose, args.drawing, args.mask, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
