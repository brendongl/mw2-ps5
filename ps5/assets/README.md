# Native PlayStation prompts and menus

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
the private mod is selected with `MW2_MODS=ps5-prompts`.

The build also replaces the controller diagrams with original DualSense artwork,
player badges with numbered icons, and five literal controller labels.

The same mod carries the menu changes, made by `mapport/examples/ps5_menus.rs` on the
prompt-patched `ui_mp.ff` and on title update 6's `patch_mp.ff` (which a mod's copy
replaces):

- main menu: PLAY LOCALLY (was Split Screen, and focused first), SYSTEM LINK, OPTIONS.
  Xbox LIVE, Download Content and the return to the campaign's menu are hidden, not
  removed: other menus share their data.
- Play Locally's setup screen is titled PLAY LOCALLY; its Game Setup's Xbox LIVE
  Unlocks entry (online stats, which this port has none of) becomes BOTS.
- BOTS opens `settings_bots`, a copy of the deathmatch rules screen: Number of Bots
  (Fill the Map, None, 1 to 14), Difficulty (Mixed, Recruit, Regular, Hardened,
  Veteran) and Teams (Mixed, Players vs Bots). Each choice sets Bot Warfare's dvars
  (`bots_manage_fill_mode`, `bots_manage_fill`, `bots_skill`, `bots_team`,
  `bots_team_force`) and a `ui_bots_*` dvar the row shows. The choice popups are copies
  of the rules screen's time limit popup.
- Options (`controls`) gets DISPLAY, a copy of its first button, which opens
  `settings_display`, made the same way: Screen Output (4K, 1440p, 1080p), Render
  Resolution (4K, 3264x1836, 2880x1620, 1440p, 1080p) and Anti-Aliasing (Auto, On, Off).
  A choice sets `ui_ps5_*` for the row and runs `ps5_display <setting> <value>`, which
  the runtime saves to `/data/mw2-ps5/display.txt` (`src/runtime/display.rs`).
- The split screen sign-in (`menu_splitscreensignin`) hides Select Save Device and
  "Sign in to save your progress." in all four panels; `controller-labels.tsv` renames
  Change Profile and Sign In Profile (Square) to Change Name and Set Name, which open
  the runtime's name keyboard (`src/runtime/signin.rs`).

Stock menus share items, scripts and expressions through pointers to earlier data;
the tool gives every piece it edits a private copy first, and its `write` reads the
file back. Every other menu of both files is unchanged (compared menu by menu).

Current remaining acceptance: full label audit and actual
native menu/gameplay/settings captures at one through four players. Generated art
alone does not pass the release gate.
