# Pokémon FireRed — Pets Edition

A personal ROM hack of Pokémon FireRed built on the [pret/pokefirered](https://github.com/pret/pokefirered)
decompilation, where all three starter Pokémon have been replaced by my pets:

| Starter slot | Now | Types | Ability | Signature |
|---|---|---|---|---|
| Squirtle | **DEMON** — husky | Ghost/Electric | Intimidate | Blue eyes, red forehead mark, Spark → Shadow Ball → Thunderbolt |
| Bulbasaur | **LUCKY** — black & tan dog | Normal | Pickup | Finds items after battles; learns Covet |
| Charmander | **FIDGY** — Amazon parrot | Normal/Flying | Keen Eye | Learns Mimic, Uproar and Hyper Voice |

Each has custom front/back battle sprites, a full-body party icon, footprint, shiny palette,
French Pokédex entries, rewritten Oak's Lab dialogue, and corrected Pokédex search sorting.
None of them evolve. All three are 100% male, like the originals they're modeled on.

## Building

Follow the upstream [INSTALL.md](INSTALL.md) — this repo builds exactly like vanilla
pokefirered. The build produces `pokefirered.gba`.

**No ROM is distributed in or by this repository.**

## Custom sprite pipeline

`custom-art/` contains the Python (Pillow) pipelines that converted AI-generated pixel art
of my pets into GBA-format sprites: background keying (flood-fill with fixed reference, or
scene-color classification for battle-mockup sources), morphological gap healing,
16-color shared palettes with reserved accent slots (eyes, tongue, beak…), icon remapping
restricted to the game's three shared icon palettes, and JASC palette generation including
programmatic shiny variants. Each `*-art/convert.py` is self-contained.

Made with [Claude Code](https://claude.com/claude-code).
