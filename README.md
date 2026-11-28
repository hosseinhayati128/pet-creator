# Pet Creator

Create and preview animated 2D mascots for desktop apps, games, and other projects. Pet Creator is a Codex plugin that bundles the `create-pet-assets` skill and a local Python sprite packer.

## Use in Codex

Open this repository in Codex and find **Pet Creator** in the Plugins directory under the repo's **Pet Creator** marketplace. Install it and open a new chat. To make the marketplace available across projects, add the clone with `codex plugin marketplace add /path/to/pet-creator`. See the [Codex plugin guide](https://developers.openai.com/plugins/build/plugins#install-a-local-plugin-manually) for supported installation surfaces.

Ask for a pet and describe where it will be used, what events it should react to, and any style or size constraints. For example, “Use Pet Creator to make a desk owl that blinks while idle and waves when a reminder fires.” You can also point Codex directly to the [skill](plugins/pet-creator/skills/create-pet-assets/SKILL.md).

## Output

The skill follows the destination's asset format when it has one. The default [portable pack](plugins/pet-creator/skills/create-pet-assets/references/portable-pack.md) contains a transparent PNG sprite sheet, a JSON manifest with frame timings and a shared anchor, and an animated GIF. The destination app uses the sprite pack with its own event and playback logic.

## Run the packer

With Python 3.10 or newer, install Pillow into your project's environment and run the packer with a [source manifest](plugins/pet-creator/skills/create-pet-assets/references/portable-pack.md) and a new destination folder.

```sh
python -m pip install -r plugins/pet-creator/skills/create-pet-assets/requirements.txt
python plugins/pet-creator/skills/create-pet-assets/scripts/pack_pet.py source.json pet-pack
python -m unittest discover -s tests -v
```
