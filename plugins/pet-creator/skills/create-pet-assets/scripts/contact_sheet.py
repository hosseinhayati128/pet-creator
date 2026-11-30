"""Render a frame-by-frame review from a validated portable pack."""

from pathlib import Path

from PIL import Image, ImageDraw


def draw_label(
    draw: ImageDraw.ImageDraw, position: tuple[int, int], text: str, width: int, font_size: int,
) -> None:
    text = " ".join(text.split())
    label = text[:width]
    if label != text or draw.textbbox((0, 0), label, font_size=font_size)[2] > width:
        low, high = 0, len(label)
        while low < high:
            middle = (low + high + 1) // 2
            candidate = label[:middle].rstrip() + "..."
            if draw.textbbox((0, 0), candidate, font_size=font_size)[2] <= width:
                low = middle
            else:
                high = middle - 1
        label = label[:low].rstrip() + "..."
    draw.text(position, label, fill="#f4efe5", font_size=font_size)


def save_contact_sheet(path: Path, manifest: dict, atlas: Image.Image) -> None:
    groups = [
        (name, [(frame, f"{index:02d}  ·  {frame['duration_ms']} ms")
                for index, frame in enumerate(clip["frames"], 1)])
        for name, clip in manifest["animations"].items()
    ]
    if manifest.get("look_directions"):
        groups.append(("Look directions", [
            (pose, f"{pose['degrees']:g}°") for pose in manifest["look_directions"]
        ]))

    frame_width, frame_height = manifest["frame_size"]
    anchor_x, anchor_y = manifest["anchor"]
    columns = min(8, max(len(frames) for _, frames in groups))
    tile_width, tile_height, margin = 112, 122, 16
    rows = sum((len(frames) + columns - 1) // columns for _, frames in groups)
    width = max(336, columns * tile_width + 2 * margin)
    height = 58 + len(groups) * 22 + rows * tile_height
    sheet = Image.new("RGB", (width, height), "#222a36")
    draw = ImageDraw.Draw(sheet)
    label_width = width - 2 * margin
    draw_label(draw, (margin, 12), manifest["name"], label_width, 16)
    draw.text((margin, 34), f"{frame_width} x {frame_height} px   ·   + shared anchor",
              fill="#c8d3e3", font_size=12)

    checkerboard = Image.new("RGB", (104, 104), "#334052")
    check = ImageDraw.Draw(checkerboard)
    for y in range(0, 104, 8):
        for x in range((y // 8 % 2) * 8, 104, 16):
            check.rectangle((x, y, x + 7, y + 7), fill="#3c4a5e")

    top = 56
    scale = 94 / max(frame_width, frame_height)
    thumb_width = max(1, round(frame_width * scale))
    thumb_height = max(1, round(frame_height * scale))
    resampling = Image.Resampling.LANCZOS if scale < 1 else Image.Resampling.NEAREST
    for title, frames in groups:
        draw_label(draw, (margin, top), title, label_width, 14)
        top += 22
        for index, (frame, label) in enumerate(frames):
            tile_x = margin + index % columns * tile_width
            tile_y = top + index // columns * tile_height
            sheet.paste(checkerboard, (tile_x, tile_y))
            x, y = frame["x"], frame["y"]
            sprite = atlas.crop((x, y, x + frame_width, y + frame_height))
            thumb = sprite.resize((thumb_width, thumb_height), resampling)
            left = tile_x + (104 - thumb_width) // 2
            upper = tile_y + (104 - thumb_height) // 2
            sheet.paste(thumb, (left, upper), thumb)

            mark_x = left + anchor_x * thumb_width // frame_width
            mark_y = upper + anchor_y * thumb_height // frame_height
            draw.line((mark_x - 3, mark_y, mark_x + 3, mark_y), fill="#ffdc92")
            draw.line((mark_x, mark_y - 3, mark_x, mark_y + 3), fill="#ffdc92")
            draw.text((tile_x + 3, tile_y + 107), label, fill="#c8d3e3", font_size=11)
        top += (len(frames) + columns - 1) // columns * tile_height

    sheet.save(path)
