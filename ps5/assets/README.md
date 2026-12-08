# Native PlayStation prompts (MVP gate, not yet accepted)

`python3 ps5/assets/build-prompts.py --out /absolute/fresh/private/directory`
uses the owned `mw2/game` fastfiles, Rust1.97.1 and Python/Pillow. The host Vulkan
loader symlink is prepared by `ps5/build-host.py`. Generated fastfiles, decoded
textures and fonts are private game assets and must never be published.

The inspector reads the game's font glyph UVs. Original vector-style prompt art
covers Cross/Circle/Square/Triangle, L1/R1/L2/R2, sticks/L3/R3, Options and touchpad.
The Xbox Back mapping remains touchpad; gameplay mappings are unchanged. The
patcher preserves native formats, dimensions, UVs, original compression blocks
outside changed pixels, and zone offsets. It requires a unique embedded
image payload (including every packed mip level) and verifies decompressed output bytes. Stock fastfiles stay intact;
the private mod is selected with `MW2_MODS=ps5-prompts-v3`.

The build also replaces the controller diagrams with original DualSense artwork,
player badges with numbered icons, and five literal controller labels.

Current remaining acceptance: full label audit and actual
native menu/gameplay/settings captures at one through four players. Generated art
alone does not pass the release gate.
