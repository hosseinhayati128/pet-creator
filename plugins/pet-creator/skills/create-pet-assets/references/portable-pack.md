# Portable pet pack

Use Python 3.10 or newer with Pillow. If Pillow is missing, install the requirements from this skill's `requirements.txt` into the project environment.

Write a UTF-8 JSON source file alongside the approved frames. Frame paths are resolved from that file. Every animation uses equal-sized transparent PNGs with a clear margin on each side. The shared `anchor` is a pixel coordinate within one frame, measured from its top-left corner. Name animations for their intended action and give each frame a duration in milliseconds.

```json
{
  "name": "Pebble",
  "frame_size": [128, 128],
  "anchor": [64, 112],
  "animations": {
    "idle": {
      "loop": true,
      "frame_ms": 180,
      "frames": ["frames/idle-01.png", "frames/idle-02.png", "frames/idle-03.png"]
    },
    "wave": {
      "loop": false,
      "frame_ms": 140,
      "frames": ["frames/wave-01.png", "frames/wave-02.png", "frames/wave-03.png"]
    }
  }
}
```

Run the packer with the script path relative to the skill folder or with its absolute path. The destination is a new folder under an existing parent. Choose a new destination for revisions.

```sh
python scripts/pack_pet.py path/to/source.json path/to/pet-pack
```

| Output | Use |
| --- | --- |
| `pet.json` | Version 1 manifest with the sprite sheet filename, shared size and anchor, and ordered frame coordinates and durations for each animation. |
| `sprites.png` | Transparent PNG with one row per animation. The manifest gives each occupied cell's top-left `x` and `y`. |
| `preview.gif` | Labeled preview of the exported frames in manifest order. |

A consumer reads each frame rectangle using its `x`, `y`, and the shared `frame_size`. Place the anchor at the pet's current position. The manifest's `loop` and `duration_ms` drive playback. GIF timing is rounded to centiseconds.

The default pack supports frame durations of 10 through 60,000 milliseconds and atlases of up to 8,192 pixels on a side and 16,777,216 pixels in total.
