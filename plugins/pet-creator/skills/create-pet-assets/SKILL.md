---
name: create-pet-assets
description: Use when the user wants animated 2D pet, desktop companion, or mascot artwork for an app, game, site, or other project, including new characters, sprite-sheet adaptations, and motion previews.
---

# Create pet assets

Start from the destination and the moments the character should express. Deliver animation assets and a preview of the exported motion.

## Establish the target

Read the app's asset loader, manifest, or sample pack if one exists. Use its filenames, cell size, frame count, order, timing, and alpha requirements. Otherwise use the [portable pet pack](references/portable-pack.md). Ask for a missing art reference when the requested character depends on it. For an open brief, choose a simple character and a small set of motions that fit the destination.

When the user supplies an existing Pets v1 or v2 atlas, use the [Pets importer](references/portable-pack.md#import-a-pets-sprite-sheet) to carry its artwork and any gaze poses into a portable pack. Use the resulting clip names when discussing the destination's event bindings.

For each requested animation, record its name, what makes it play, and whether it loops or plays once. For an event-driven desktop companion, start with idle motion and add only the reactions the brief calls for. Choose a stable anchor inside a transparent canvas and carry it through every frame. Judge readability at the actual display size.

For a pet that looks toward a cursor or target, prepare directional poses using the anchor from its idle pose. Review up, right, down, and left first, then the intermediate poses. The [portable pack's look direction format](references/portable-pack.md#look-directions) defines playback order and angle labels.

For an app event that should trigger a one-shot, use the event ID the destination emits and link it to a non-looping clip with [app event reactions](references/portable-pack.md#app-event-reactions). Use `--preview-event` with the event ID to inspect its reaction. When two actions have opposite meanings, such as apply and undo, compare their unlabeled previews side by side in shuffled order at the intended display size. Ask a viewer which action each clip suggests. If they look interchangeable, strengthen the distinguishing pose or hold before adding detail. Include `--preview-loop` when you want to review the transition back into an ongoing activity.

Choose events from what the character and its destination actually do. A game companion might react to `treasure.found`, a website mascot to `visitor.arrived`, and a desktop pet to `pet.clicked`. If the app has no event contract yet, name the actions from the brief so they can be tested in the preview.

For a first-timer ready pose, map `timer.started` to a non-looping clip. Preview idle → ready → working with `--preview-event timer.started --preview-loop idle --preview-return-loop working`.

For a new todo saved locally, map `todo.created` to a short reaction that shows how this particular character feels about a new goal. Preview it with `--preview-event todo.created --preview-loop idle`. Keep the larger celebration for completing the task.

For a hover toolbar, author two brief glances using the same idle anchor. Map `tools.opened_above` and `tools.opened_below` to the matching one-shots. Preview each from idle with `--preview-event` and `--preview-loop idle`.

For a timer pause reaction, map `timer.paused` to a short break pose. Preview the change from work to rest with `--preview-event timer.paused --preview-loop working --preview-return-loop idle`.

For alternate click greetings, use an ordered list of one-shot animations in [greetings](references/portable-pack.md#greetings). Make the reactions distinguishable at desktop size and review them in click order in `greetings-preview.gif`.

For a draggable pet, the [drag and drop format](references/portable-pack.md#drag-and-drop) lets the app show a held pose and play a landing when the pet is placed. Line up the feature the cursor grabs at the same `drag_anchor` in every held frame. Align the landing with the same anchor as idle so the pet settles at the drop point. If the pet should dangle when carried, set `drag_sway_degrees` and check that the grip stays fixed and the silhouette fits throughout the tilt.

For a pet that dozes when left alone, use the [idle sleep format](references/portable-pack.md#idle-sleep). Keep the sleeping pose anchored in place and use subtle motion that reads at the destination's display size.

For a pre-sleep fidget, choose the ending first. A short gesture returns to idle. A longer bored-to-drowsy sequence can fill the interval up to sleep. Give the character a small activity, hold the heavy eyelids for several seconds, and settle into the first sleep pose. Keep the feet on the idle anchor. Set its start time in `idle_sleep.fidget` and review both transitions in `fidget-preview.gif`.

For a wake-up animation, finish the one-shot close to the idle pose. Check the posture, anchor, and timing across sleep, wake, and idle in `wake-preview.gif`.

For a gentler landing after a pause in a drag, author a quiet set-down and a moving-release landing. Configure [gentle placement](references/portable-pack.md#gentle-placement) and compare both reactions in `placement-preview.gif`.

## Produce the frames

Give each expression a reason to change. Decide what the pet notices, how it feels about it, and which visible feature carries the reaction at display size. A robot can narrow its visor as it inspects a find. A creature with no face can swivel an ear or open its frill. Carry the reaction across body drawings until the next beat.

When revising an approved pose, use the [expression cel workflow](references/portable-pack.md#expression-changes-in-a-held-pose) to redraw the visible features inside a mask. Split the existing hold between the original and revised drawings. Watch the change at its authored speed, with special attention to anything crossing the face.

Use supplied sprites when they fit the brief. For new art, establish a canonical character pose and use it as a visual reference for each motion, or generate a small ordered pose board that establishes the look across all requested motions. Use the host's image generation or editing tool for generated artwork. Give it clear pose direction, equal cells and gutters when packing a strip, a consistent scale and viewpoint, and a transparent background.

For a reaction with a handheld prop, choose which hand holds it and where it ends up. On the contact sheet, trace the prop from first contact through release or concealment. If the pet stows an item, show it partly tucked away before it disappears. For a left/right variant, flip each frame within its cell and preserve playback order. Check the holding hand, asymmetric markings, and lighting. Draw the opposite direction separately if flipping moves an identifying detail to the wrong side. Replay the gesture at display size to see whether the handoff or tuck reads. For a prop that splits or leaves the hand, follow each piece through the exported frames at display size. Check its first separation and its landing or exit. If a loose mark appears for one frame, compare the source drawing with the neighboring atlas cells for stray artwork or crop bleed.

For a scalable pet, use original high-detail art and author the frame canvas at or above the largest intended physical display size, including DPI scaling. Keep the shared `anchor` and any `drag_anchor` in the authored frame's pixel coordinates.

Inspect the returned image before extracting frames. Check that every requested pose exists in the expected order and that the character's features, scale, and ground contact agree. Crop and pad the approved artwork onto equal transparent canvases. Use a fixed pivot as a registration guide, with deliberate movement for gestures such as a hop. Save individual PNGs in playback order.

| Observation | Correction |
| --- | --- |
| The body shrinks when an arm, wing, or tail extends | Compare a stable landmark such as head width in the source and exported frames. If only the export changes it, fit the widest pose once and reuse that scale for the whole clip. |
| The pet changes size when switching GIFs or clips | Compare each scene’s standing pose with the same idle drawing. Match a stable body landmark and the resting pivot, then replay the join at display size. [Cross-clip sizing guide](references/portable-pack.md#keeping-a-pet-the-same-size-between-clips) |
| One body part changes size for a frame or two | Compare that part in the preceding, affected, and following frames from the exported sheet at display size. For an unexplained jump, enlarge the same area in each frame and compare its width, height, and contact point. Repair the affected area, protect overlapping hands or props, and replay the sequence at its original timing. |
| Character shifts during a stationary loop | Align the feet or intended pivot across the loop. |
| Artwork fills a cell or clips at an edge | Refit the entire motion at a consistent scale with a clear margin. |
| Expressions or markings change by accident | Regenerate affected poses using the canonical character as reference. |
| A frame blends into part of another pose | Extract from the original art with clean crop boundaries, or regenerate with wider gutters. |

## Export and review

For the portable target, run `python scripts/pack_pet.py SOURCE.json NEW-OUTPUT-DIRECTORY` with the script path resolved from this skill folder. It checks cell sizes and transparency and writes `pet.json`, `sprites.png`, and `preview.gif`. For a target with its own contract, produce its required files, run its available importer or checks, and preview those exported frames at their playback cadence.

For a hop or jump, compare frames in their exported cells at the intended display size. Follow the same foot or base landmark from rest through crouch, takeoff, apex, and landing. Keep the ground reference and artwork scale fixed. Check that the feet visibly clear the ground and settle at the resting height. On transparent art with no shadow or trailing effects, the bottom visible pixel in each frame can help measure lift. With effects, inspect the feet directly. Play the incoming loop, the jump once, and the destination's next loop at their authored timings.

For direction changes, use the [turn preview](references/portable-pack.md#preview-a-turn-from-both-feet) to compare the same reversal from opposite foot contacts. Follow the leading foot from the incoming gait through the pivot to the first outgoing stride. Review both travel directions at the destination size.

For a planted hand, foot, or other fixed contact, use the [contact preview](references/portable-pack.md#preview-a-planted-contact) at the intended display size. Use the actual frame placements, mark the same visible feature through the grip, and review the release with the contact marker cleared.

For a stretch and recoil, review the source strip alongside the packed clip at the pet's display size. Pick a fixed landmark and a moving tip, such as a shoulder and fingertips or a robot housing and its gripper. Follow their separation through the wind-up, full reach, and rebound. Check that the attachment stays connected and the recoil has a readable landing pose. If the reach reads in the source but collapses in playback, inspect the crop, shared scale, frame order, and exposure times. If the source poses already look alike, redraw the weak beat and replay the repaired clip with its neighbors.

For reactions that could be mistaken for another action, add `--unlabeled-event-preview` to a `--preview-event` run. Show `event-preview-unlabeled.gif` before naming the clip. Ask which action the viewer saw and which movement suggested it. Compare their description with the intended reaction. If two gestures read alike, revise the distinguishing pose and repeat the check.

Inspect a motion preview from the exported frames. Check loop joins, one-shot starts and landings, and how the animation reads at the intended size. Repair or identify issues that survive the structural checks. Share the preview and file paths. Save assets locally for the requested destination and use its runtime actions if app integration is part of the request.

For an event that changes the pet's state, render the whole handoff using `--event-preview-size` and the incoming and return loops. Inspect the visible contact pose, prop placement, and first return frame at the app's display size. See [motion previews at display size](references/portable-pack.md#motion-previews-at-display-size).

To inspect one clip from a finished pack, use [the clip preview command](references/portable-pack.md#preview-a-single-clip). Use it to judge the timing of an action or trace a prop through its frames.

Add `--contact-sheet` when reviewing alignment, pose coverage, or gaze. Compare frames on the shared anchor, then inspect the motion at the intended display size. Use the labeled frame numbers to identify the poses that need repair.

When a portable pet has interactions, add `--interactive-preview` and open the exported `preview.html` in a browser. Try the reaction buttons from their intended base loops and check where each reaction should settle. Share the HTML file so the user can try those interactions offline. See the [interactive preview](references/portable-pack.md#interactive-preview).

For a scalable portable pack, use the optional [size preview](references/portable-pack.md#preview-display-sizes) to check readability at representative physical display sizes.

For variety during any long-running state, configure [activity rotations](references/portable-pack.md#activity-rotations) and review the full rotation preview at the destination size.
