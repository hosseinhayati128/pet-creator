"""Convert a local v1 or v2 Pets sprite sheet into a portable Pet Creator pack."""

import argparse
import json
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

from pack_pet import integer_pair, pack_pet


CELL_WIDTH = 192
CELL_HEIGHT = 208
ATLAS_COLUMNS = 8

# Layout and default durations of the documented Codex v1 states.
ANIMATION_ROWS = (
    ("idle", True, (280, 110, 110, 140, 140, 320)),
    ("run_right", True, (120,) * 7 + (220,)),
    ("run_left", True, (120,) * 7 + (220,)),
    ("wave", False, (140,) * 3 + (280,)),
    ("jump", False, (140,) * 4 + (280,)),
    ("failed", False, (140,) * 7 + (240,)),
    ("waiting", True, (150,) * 5 + (260,)),
    ("working", True, (120,) * 5 + (220,)),
    ("review", True, (150,) * 5 + (280,)),
)


def read_cell(atlas: Image.Image, row: int, column: int, padding: int = 0) -> Image.Image:
    x, y = column * CELL_WIDTH, row * CELL_HEIGHT
    cell = atlas.crop((x, y, x + CELL_WIDTH, y + CELL_HEIGHT))
    return ImageOps.expand(cell, border=padding) if padding else cell


def import_pets_atlas(
    source: Path, destination: Path, name: str, anchor: tuple[int, int] | None = None,
    *, interactive_preview: bool = False, contact_sheet: bool = False,
) -> None:
    if destination.exists() or destination.is_symlink():
        raise ValueError(f"Output already exists: {destination}")
    with Image.open(source) as image:
        if image.format not in ("PNG", "WEBP") or getattr(image, "n_frames", 1) != 1:
            raise ValueError("The source must be a single PNG or WebP sprite sheet.")
        if image.size not in ((1536, 1872), (1536, 2288)):
            raise ValueError(f"Expected 1536×1872 (v1) or 1536×2288 (v2), got {image.width}×{image.height}.")
        atlas = image.convert("RGBA")

    bounds = read_cell(atlas, 0, 0).getchannel("A").getbbox()
    if bounds is None:
        raise ValueError("The first idle frame (row 1, column 1) is fully transparent.")
    if anchor is None:
        anchor = (CELL_WIDTH // 2, bounds[3] - 1)
    anchor_x, anchor_y = integer_pair(list(anchor), "anchor")
    if not (0 <= anchor_x < CELL_WIDTH and 0 <= anchor_y < CELL_HEIGHT):
        raise ValueError("The anchor must be inside the source cell.")

    # Any visible cell edge requires the same transparent border on every frame.
    x_projection, y_projection = atlas.getchannel("A").getprojection()
    padding = int(
        any(x_projection[::CELL_WIDTH])
        or any(x_projection[CELL_WIDTH - 1 :: CELL_WIDTH])
        or any(y_projection[::CELL_HEIGHT])
        or any(y_projection[CELL_HEIGHT - 1 :: CELL_HEIGHT])
    )
    spec = {
        "name": name,
        "frame_size": [CELL_WIDTH + 2 * padding, CELL_HEIGHT + 2 * padding],
        "anchor": [anchor_x + padding, anchor_y + padding],
        "animations": {},
    }

    with tempfile.TemporaryDirectory(prefix=".pets-atlas-", dir=destination.parent) as scratch:
        root = Path(scratch)
        for row, (clip, loop, durations) in enumerate(ANIMATION_ROWS):
            frames = []
            for column in range(ATLAS_COLUMNS):
                cell = read_cell(atlas, row, column, padding)
                if column >= len(durations):
                    if cell.getchannel("A").getbbox():
                        raise ValueError(f"Unused cell has visible pixels at row {row + 1}, column {column + 1}.")
                    continue
                filename = f"{clip}-{column + 1:02d}.png"
                cell.save(root / filename)
                frames.append(filename)
            spec["animations"][clip] = {"loop": loop, "frame_ms": durations, "frames": frames}

        if atlas.height == 2288:
            directions = []
            for row in (9, 10):
                for column in range(ATLAS_COLUMNS):
                    filename = f"look-{len(directions) + 1:02d}.png"
                    read_cell(atlas, row, column, padding).save(root / filename)
                    directions.append(filename)
            spec["look_directions"] = directions

        manifest = root / "source.json"
        manifest.write_text(json.dumps(spec), encoding="utf-8")
        pack_pet(manifest, destination, interactive_preview=interactive_preview, contact_sheet=contact_sheet)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local Pets v1 or v2 PNG or WebP atlas")
    parser.add_argument("destination", type=Path, help="New output directory under an existing parent")
    parser.add_argument("--name", help="Display name for the portable pet")
    parser.add_argument("--anchor", type=int, nargs=2, metavar=("X", "Y"), help="Override the shared in-frame anchor")
    parser.add_argument("--interactive-preview", action="store_true", help="Write a standalone preview.html")
    parser.add_argument("--contact-sheet", action="store_true", help="Write a contact-sheet.png")
    args = parser.parse_args()
    try:
        import_pets_atlas(
            args.source, args.destination, args.source.stem if args.name is None else args.name,
            tuple(args.anchor) if args.anchor else None,
            interactive_preview=args.interactive_preview, contact_sheet=args.contact_sheet,
        )
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        parser.exit(1, f"Pets import error: {error}\n")
    print(f"Imported {args.source.name} as a portable pet pack in {args.destination}")


if __name__ == "__main__":
    main()
