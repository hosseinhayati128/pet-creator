# Pet Creator

Create and preview animated 2D mascots for desktop apps, games, and other projects. Pet Creator is a Codex plugin that bundles the `create-pet-assets` skill and a local Python sprite packer.

## Luffy showcase

Luffy’s Stopwatch Overlay pack shows how a pet can react in character to clicks and app events.

| First timer starts | Click greetings | Gear 5 celebration |
| --- | --- | --- |
| <img src="docs/media/luffy-timer-start.gif" width="256" alt="Luffy pulls down his straw hat and settles into his working animation"> | <img src="docs/media/luffy-greetings.gif" width="256" alt="Luffy waves and then laughs on successive clicks"> | <img src="docs/media/luffy-gear-five.gif" width="256" alt="Luffy transforms into Gear 5, jumps, and lands"> |
| The `timer.started` event plays the hat pull before the working loop. | Successive clicks alternate between a wave and a laugh. | A finished countdown or completed todo triggers the jump. |

### Pick up and drop

Luffy dangles by his vest as the cursor carries him. On release, the `pet.dropped` reaction lands him at the new spot.

<img src="docs/media/luffy-drag-and-drop.gif" width="576" alt="A drawn mouse cursor picks Luffy up by his vest, carries him across the screen, then releases him to land at the new spot">

### Bored to sleep

After 35 seconds of inactivity, Luffy starts to fidget. His eyelids grow heavy, he sits down, and he falls asleep at the one-minute mark. The GIF begins at the fidget and plays the full 25-second reaction and one breathing loop at their original pace.

<img src="docs/media/luffy-bored-to-sleep.gif" width="256" alt="Luffy looks bored, grows drowsy, then sits cross-legged and falls asleep">

### Facial expressions during a held pose

On the left, Luffy hides the meat, freezes mid-chew, and tries to whistle innocently. On the right, his determined stare gives way to drooping eyelids and a yawn. The two scenes play at their original pace.

<img src="docs/media/luffy-expressions.gif" width="320" alt="Luffy sneaks a bite on the left and struggles to stay awake on watch on the right">

Pet Creator can apply a masked redraw to an existing pose. A robot can squint through its visor while its gripper holds steady, for example. [Create an expression cel](plugins/pet-creator/skills/create-pet-assets/references/portable-pack.md#expression-changes-in-a-held-pose)

## Use in Codex

Open this repository in Codex and find **Pet Creator** in the Plugins directory under the repo's **Pet Creator** marketplace. Install it and open a new chat. To make the marketplace available across projects, add the clone with `codex plugin marketplace add /path/to/pet-creator`. See the [Codex plugin guide](https://developers.openai.com/plugins/build/plugins#install-a-local-plugin-manually) for supported installation surfaces.

Ask for a pet and describe where it will be used, what events it should react to, and any style or size constraints. For example, “Use Pet Creator to make a game companion that hops when it discovers treasure. Give me a clickable preview where I can try the reaction.” You can also point Codex directly to the [skill](plugins/pet-creator/skills/create-pet-assets/SKILL.md).

## Output

The skill follows the destination's asset format when it has one. The default [portable pack](plugins/pet-creator/skills/create-pet-assets/references/portable-pack.md) contains a transparent PNG sprite sheet, a JSON manifest with frame timings and a shared anchor, and an animated GIF. The destination app uses the sprite pack with its own event and playback logic.

Add `--interactive-preview` to export a self-contained `preview.html`. Open it in a browser to choose a base animation, try the pet's reactions, and see where it settles afterward.

Add `--contact-sheet` to compare all poses with frame numbers, durations, gaze angles, and a shared anchor. You can also [import a Pets v1 or v2 sprite sheet](plugins/pet-creator/skills/create-pet-assets/references/portable-pack.md#import-a-pets-sprite-sheet) into the same portable format.

Use the [contact preview](plugins/pet-creator/skills/create-pet-assets/references/portable-pack.md#preview-a-planted-contact) to review a hand gripping a ledge, a foot staying planted, or a prop holding a contact point. It exports a GIF with a fixed guide and reports drift in the marked frames.

Use the [turn preview](plugins/pet-creator/skills/create-pet-assets/references/portable-pack.md#preview-a-turn-from-both-feet) to compare a change of direction with either foot leading, from the last incoming stride through the first outgoing stride.

## Run the packer

With Python 3.10 or newer, install Pillow into your project's environment and run the packer with a [source manifest](plugins/pet-creator/skills/create-pet-assets/references/portable-pack.md) and a new destination folder.

```sh
python -m pip install -r plugins/pet-creator/skills/create-pet-assets/requirements.txt
python plugins/pet-creator/skills/create-pet-assets/scripts/pack_pet.py source.json pet-pack --interactive-preview
python -m unittest discover -s tests -v
```
