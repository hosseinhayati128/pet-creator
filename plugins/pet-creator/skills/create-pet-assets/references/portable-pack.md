# Portable pet pack

Use Python 3.10 or newer with Pillow. If Pillow is missing, install the requirements from this skill's `requirements.txt` into the project environment.

Write a UTF-8 JSON source file alongside the approved frames. Frame paths are resolved from that file. Every animation uses equal-sized transparent PNGs with a clear margin on each side. The shared `anchor` is a pixel coordinate within one frame, measured from its top-left corner. Name animations for their intended action and give each frame a duration in milliseconds.

Set `frame_ms` to one integer for an even cadence or to a list with one duration per frame in playback order. A longer first hold followed by short blink frames gives an idle loop a quieter rhythm.

```json
{
  "name": "Pebble",
  "frame_size": [128, 128],
  "anchor": [64, 112],
  "animations": {
    "idle": {
      "loop": true,
      "frame_ms": [1800, 80, 120],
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
| `sprites.png` | Transparent PNG with one row per animation and an optional final row of look poses. The manifest gives each occupied cell's top-left `x` and `y`. |
| `preview.gif` | Labeled preview of the exported animations and any look poses in manifest order. |
| `preview.html` | Optional standalone interactive preview of looping animations, mapped events, and individual reactions. |
| `contact-sheet.png` | Optional visual review of every animation frame and gaze pose with a common anchor mark. |
| `greetings-preview.gif` | Greetings in click order with a short idle hold before each when an idle loop exists. |
| `fidget-preview.gif` | Pre-sleep one-shot at authored timing, framed by short idle holds when available. |
| `wake-preview.gif` | Focused preview when the pack has a wake-up animation. |
| `drag-sway-preview.gif` | The first held frame tilting to either side of the grip when drag sway is enabled. |
| `size-preview.png` | Optional labeled comparison of the representative frame at requested display sizes. |

A consumer reads each frame rectangle using its `x`, `y`, and the shared `frame_size`. Place the anchor at the pet's current position. The manifest's `loop` and `duration_ms` drive playback. GIF timing is rounded to centiseconds.

The default pack supports frame durations of 10 through 60,000 milliseconds and atlases of up to 8,192 pixels on a side and 16,777,216 pixels in total.

## Keeping a pet the same size between clips

Use the approved idle drawing as a ruler for all clips shown in the same view. On its full transparent canvas, measure a stable body feature and mark the resting pivot. For Luffy, the straw-hat brim gives a width, the crown gives a height above ground, and the sandal soles mark the ground line. A hovering robot could use its chassis width and the center of its visor.

Compare an upright pose from each clip with idle in that same coordinate system. If one scene was drawn or cropped at a different scale, match its body landmark to idle and carry that scale through the scene. Frame large props and effects around the registered character. Fitting each scene to the outermost painted pixel can shrink the pet as soon as a flag or fishing rod enters. Keep the intended drop in a crouch and the clearance under a jump.

Export and display the full cells at one shared size. At the actual display size, play the outgoing recovery pose, the join, and the incoming action back to back. Also compare the first distinct standing pose on either side of a shared idle frame. An identical idle cel can hide a size jump one frame later.

## Expression changes in a held pose

Start with the exact pose where the pet notices something. For example, a moth inspecting a lantern might lift one antenna when the light flickers. Luffy checks over his shoulder when he hides food, goes wide-eyed when caught chewing, then purses his lips to look innocent. Choose reactions that fit the character and the cause.

For an expression inside an existing silhouette, draw the new features on the same canvas and align them to fixed landmarks such as the bridge of the nose or the rim of a visor. Paint a grayscale mask over the features being replaced. White reveals the redraw, black protects the original, and gray softens the boundary. Keep any foreground fingers, glasses, or props black. Transparent pixels in the mask or redraw also preserve the original.

```sh
python scripts/make_expression_cel.py frames/inspect.png art/squint.png art/visor-mask.png frames/inspect-squint.png
```

The helper writes a new PNG with the pose's original alpha and canvas. Use a full pose drawing for motion that changes the silhouette, such as a raised antenna. If the pet moves on the next drawing, register the expression to that pose before carrying it forward.

To let the eyes react during an 800 ms inspection, split that hold in the source clip. Here the pet watches the object for 240 ms and squints for the remaining 560 ms.

```json
{"loop": false, "frames": ["frames/inspect.png", "frames/inspect-squint.png"], "frame_ms": [240, 560]}
```

Play the exported clip at the pet's display size. The change should be legible while the body holds still. Inspect both drawings for a second eyelid, a shifted marking, or a prop edge covered by the redraw.

## Import a Pets sprite sheet

Convert a local Pets PNG or WebP atlas into a portable pack with the same artwork. The importer reads the 8×9 v1 grid or the 8×11 v2 grid of 192×208 cells. It preserves all sixteen clockwise gaze poses from v2. The nine animation clips use the published Codex v1 durations as portable defaults. [Codex row and timing reference](https://github.com/openai/skills/blob/main/skills/.curated/hatch-pet/references/animation-rows.md)

```sh
python scripts/import_pets_atlas.py Luffy-spritesheet.png luffy-pack --name Luffy --contact-sheet --interactive-preview
```

The importer estimates the shared anchor at the horizontal center and the lowest visible pixel row of the first idle frame. Specify `--anchor X Y` in source-cell coordinates to use a different pivot. If a sprite touches a cell edge, the importer adds a one-pixel transparent border to every exported frame and shifts the anchor with the artwork. The padded frames are 194×210 pixels. The destination app selects the clip to play for each interaction.

## Contact sheet

Use `--contact-sheet` with the packer or importer. Open `contact-sheet.png` to compare each frame against the transparency checkerboard and the shared anchor cross. Each frame label gives its index and duration. Gaze labels give the clockwise angle from up. Review the sheet for clipping and pose consistency, then use the motion preview to assess timing.

## Interactive preview

Add `--interactive-preview` and open the resulting `preview.html` locally. The page contains the exported sprite sheet and frame timings, so it can be shared as a single file and opened offline.

```sh
python scripts/pack_pet.py path/to/source.json path/to/pet-pack --interactive-preview
```

For example, map `treasure.found` to `happy_hop` in `event_reactions`. Choose an idle or exploration loop and click **Treasure found** to watch the hop. **After reaction** can return to the base or switch to another loop. A pack with no loops holds the last frame of the reaction. One-shot animations without a mapping get their own buttons.

Buttons fire the authored clips immediately. The destination still defines when its events fire and which reactions can interrupt each other.

## Preview display sizes

Add `--preview-sizes` to compare the same frame at several physical display sizes.

```sh
python scripts/pack_pet.py path/to/source.json path/to/pet-pack --preview-sizes 96 192
```

Supply up to six sizes from 1 to 1,024 pixels. Each number sets the longest side of the entire frame, including transparent margins. The preview uses the first frame of `idle` when available. The fallback is the first authored loop or, for one-shot-only packs, the first animation. Each sample shows the frame dimensions and uses a checkerboard to make transparency visible. The packer uses Lanczos for reduction and nearest-neighbor for enlargement.

## Look directions

Add an optional top-level `look_directions` array with 4, 8, or 16 equally spaced poses. Start with up and continue clockwise. Four cardinal poses use this order.

```json
"look_directions": ["frames/up.png", "frames/right.png", "frames/down.png", "frames/left.png"]
```

Eight poses use 45° steps. Sixteen poses use 22.5° steps. Keep the feet or other chosen pivot in the same place as the normal idle pose, and check the gaze against the angle labels in the preview. The exported array gives each pose's `degrees`, `x`, and `y`. Up is 0°, right is 90°, down is 180°, and left is 270°. The consumer selects the pose closest to its target direction.

## App event reactions

Add an optional top-level `event_reactions` object when a named event should play a one-shot animation. Keys are case-sensitive event IDs from the destination app. Each value must be the name of an animation in the same pack with `loop` set to `false`.

```json
"event_reactions": {
  "countdown.near_end": "heads_up",
  "timer.started": "ready_to_work",
  "todo.created": "eager_step",
  "tools.opened_above": "glance_up",
  "tools.opened_below": "glance_down",
  "timer.paused": "take_a_breather",
  "task.done": "celebrate"
}
```

The destination app emits events and decides when a reaction can interrupt another animation. For example, Stopwatch emits `countdown.near_end` when a running countdown passes below ten seconds. The GIF preview shows the reaction clips with the other animations. Packs can omit the mapping when their destination handles playback directly.

To preview a specific event, add `--preview-event EVENT` to the packer command. Add `--preview-loop LOOP` to play one cycle of that animation on each side of the reaction. For example, a pack mapping `timer.lap` to a salute can use `--preview-event timer.lap --preview-loop working`. Inspect the transitions in `event-preview.gif` at the authored frame timings. Add `--unlabeled-event-preview` to also export `event-preview-unlabeled.gif` with the same sequence and timing. Use it to ask a viewer what the gesture communicates before showing the clip name.

Emit `timer.started` when a successful start or resume takes the running timer count from zero to one. Restoring an already-running workspace and starting another concurrent timer should preserve the working loop. For a brim pull, show the reach, hold the lowered brim, then lift the chin before returning to work. Keep the feet anchored.

Emit `todo.created` once after the new task is saved locally. Opening or canceling the editor, editing an existing task, and later sync retries should leave the current animation alone. For an eager step, turn the eyes toward the goal, then draw three distinct silhouettes: crouched push-off, grinning raised-foot stride, and arms-out landing. Check the middle poses side by side at desktop size, and return to the standing anchor. Resume the current idle or working loop afterward.

For a pet toolbar, select the event from the final on-screen placement once per opening. Play it while the pet is idle. Keep each gaze brief (roughly half a second), then return to idle or cursor tracking. Timer and direct pet interactions take priority. Both mappings are optional.

Stopwatch emits `timer.paused` when the user pauses the last running timer. Resuming a timer interrupts the break. Set `--preview-return-loop idle` alongside `--preview-loop working` to review an event that changes the resting state. With only `--preview-return-loop`, the preview starts on the reaction itself.

### Motion previews at display size

Set `--event-preview-size` with `--preview-event` to also export `event-preview-at-size.gif`. The number specifies the longest side of the GIF in pixels. The packer scales each complete sprite cell by the same factor, preserving the canvas proportions and the pet's position within it. The GIF shows the selected incoming loop, the reaction, and the selected return loop, with the same playback timing as the main event preview.

```sh
python scripts/pack_pet.py source.json output --preview-event timer.paused --preview-loop working --preview-return-loop idle --event-preview-size 96
```

View the GIF at its actual pixel size and check the full transition. A prop, contact pose, or expression that reads in an enlarged contact sheet may disappear at the in-app size.

### Preview a single clip

Use the exported `pet.json` and its sprite sheet to preview a named animation.

```sh
python scripts/preview_clip.py pet-pack/pet.json greeting greeting.gif --size 96
```

The preview repeats the selected clip with its authored timing. It uses the full cell dimensions by default and supports sizes up to 1024 pixels on the longest side. Use a single-clip preview to inspect an action and the event preview above to inspect its transitions.

### Preview a turn from both feet

Pick the last incoming gait frame before each foot's turn and the first outgoing frame after each turn. Frame indices start at zero. Supply the two turn clips in the same order as their incoming contacts. A pet with one shared turn can use the same clip twice.

```sh
python scripts/preview_turn.py pet-pack/pet.json turn.gif --incoming run_right --outgoing run_left --turns pivot_near_left pivot_far_left --contacts 0 4 --exit-frames 0 0 --size 96
```

The two columns show one incoming cycle ending on each selected contact, the authored turn, and one outgoing cycle. Both play against one clock at the exported frame durations. Watch the planted foot, hip and gaze through each join. Repeat with the clips for the opposite direction. This preview uses the exported cell placements. Use the contact preview with the app's movement offsets to measure a planted landmark in world coordinates.

### Preview a planted contact

Use the exported pack and a separate review JSON file. Mark the same hand, foot, or prop feature in each planted frame, using the frame's source pixel coordinates. Set each offset to the placement the destination uses on screen. The target and offsets share the same scene coordinates. Use `null` after release or before contact.

```json
{
  "clip": "grab",
  "target": [115, 64],
  "guide": "right",
  "frames": [
    {"offset": [20, 0], "landmark": [95, 64]},
    {"offset": [24, -10], "landmark": [91, 74]},
    {"offset": [32, -20], "landmark": null}
  ]
}
```

```sh
python scripts/preview_contact.py pet-pack/pet.json contact.json contact.gif --size 96
```

The GIF shows a guide extending from the target and a colored dot at each marked contact. The JSON report measures drift in source pixels and flags marks on transparent pixels. The command keeps the GIF for review and returns a failing status when a mark is off the sprite or farther from the target than `--tolerance` (2 source pixels by default). Keep the same drawn feature marked throughout the grip. Use `--size` to review the contact at its in-app size.

## Greetings

Use the optional `"greetings": ["wave", "laugh"]` to cycle through reactions on successive clicks or taps. Each entry names a distinct non-looping animation. The host starts at the first entry when the pet opens, advances only on a greeting it actually plays, and wraps back to the beginning. Dragging and clicks ignored during a higher-priority animation preserve the next greeting. After each one-shot, return to the current idle or working loop. Omitting the field keeps the host's usual greeting.

## Drag and drop

Set the optional `drag_animation` field to an animation from the same pack with `loop` set to `true`. The host app plays it from pickup until release. A single-frame loop works for a steady held pose.

Add an optional `drag_anchor` to place the cursor's hotspot at a specific grip point during the drag. Give its integer `[x, y]` coordinates from the top-left of a held frame and align the same feature at that point in every frame of the drag loop.

```json
"drag_animation": "held",
"drag_anchor": [90, 21],
"drag_sway_degrees": 4,
"event_reactions": {
  "pet.dropped": "land"
}
```

An app that emits `pet.dropped` can use the event mapping to play a one-shot landing once the position is saved. Keep the landing and idle feet at the same anchor. The preview includes both clips at their authored durations.

The optional `drag_sway_degrees` field sets the maximum tilt in either direction. Supply a number greater than 0 and at most 45, plus a `drag_anchor`. During a horizontal drag, rotate the held sprite about that grip so the lower body trails the motion. Ease back to upright when movement stops and clear the rotation on release or interruption. Check the first pose in `drag-sway-preview.gif` and leave enough transparent margin for every held frame at both extremes.

### Gentle placement

Set the optional `place_after_still_ms` to a positive integer in milliseconds (up to 2,147,483,647). Map both `pet.placed` and `pet.dropped` to one-shot animations in `event_reactions`. For example, Stopwatch uses 400 ms. When a moved pet is released, the host measures time since its last movement and plays the gentle clip if the threshold has elapsed. Moving again resets the delay. Keep both landings aligned with the idle pose. The packer writes `placement-preview.gif` showing the gentle landing first and the moving release second.

## Idle sleep

Add an optional `idle_sleep` object to let a host play a dedicated sleep loop after a quiet period. Set `animation` to a looping animation from the same pack and `after_ms` to a positive integer up to 2,147,483,647.

```json
"idle_sleep": {
  "animation": "sleep",
  "after_ms": 60000
}
```

The host tracks pet activity, animates sleep while the pet is idle, and returns to the appropriate state when a wake trigger arrives. Stopwatch for Windows uses a nearby cursor, a press, or active timer work as wake triggers. Keep the resting pose on the same anchor as the idle art. The preview includes the sleep loop at its authored frame durations.

Set the optional `idle_sleep.wake_animation` to an animation from the same pack with `loop` set to `false`.

```json
"idle_sleep": {
  "animation": "sleep",
  "after_ms": 60000,
  "wake_animation": "wake",
  "fidget": {"animation": "curious", "after_ms": 35000}
}
```

The optional `fidget` names a non-looping clip. Its positive integer `after_ms` counts from the same last activity as sleep. Allow enough time for its full duration before the sleep deadline. Play it once per idle stretch. A shorter clip returns to idle without restarting the inactivity clock. When the frame durations exactly fill the remaining time, transition directly to sleep. For example, a 25,000 ms clip starting at 35,000 ms leads into sleep at 60,000 ms. The focused preview includes one cycle of the sleep pose for this ending. A nearby cursor, press, drag, timer start or event can take over immediately. If the host resumes after the sleep deadline, go straight to sleep. Older packs can omit this field.

The packer writes `wake-preview.gif` with one cycle of sleep, the wake-up animation, and the `idle` loop when present. The host decides which wake triggers play it. In Stopwatch, an approaching cursor plays the wake-up animation. Clicks, drags, and timers can take over immediately.

## Activity rotations

Use an optional rotation on any long-running animation. For example:

```json
{"activity_rotations":{"watch":{"clips":["inspect","snack"],"rare":["dance"],"first_ms":[30000,45000],"interval_ms":[60000,120000],"rare_interval_ms":720000}}}
```

The key names a looping animation. Each diversion names a distinct one-shot. An empty rare list is valid. Count time while the state is active, draw each regular clip once per shuffled round, and carry recent choices across pauses. Give user actions priority. Rare clips take an occasional regular slot. The packer exports a numbered GIF per rotation showing each diversion between base cycles at authored frame timings. Waiting intervals are omitted for review.
