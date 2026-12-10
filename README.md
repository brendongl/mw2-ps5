# MW2 Recompiled — native PS5 port

Call of Duty: Modern Warfare 2 (2009, Xbox 360) multiplayer, running as a native
PlayStation 5 homebrew application with four-player split screen.

This is a port of [PaulCombal/mw2-recompiled](https://github.com/PaulCombal/mw2-recompiled),
which recompiles the Xbox 360 game ahead of time and translates its graphics to
Vulkan. All of the hard work is theirs. This fork adds a PS5 platform layer:
startup, memory, display, audio, controllers, saves and packaging. The upstream
README is kept as [README.upstream.md](README.upstream.md).

**This repository contains no game.** There is no game code, no game data and no
ready-made build here, and there never will be. You build it yourself from an
Xbox 360 disc you own. See [Legal](#legal).

## Status

Development build, tested on one console: a base PS5 (CFI-1218A) on firmware 12.20.

| | |
|---|---|
| Mode | Offline multiplayer, 1 to 4 players in split screen (**Play Locally**), with bots |
| Bots | [Bot Warfare](https://github.com/ineedbots/iw4_bot_warfare), which the builder downloads. On by default and filling the map; set them in Play Locally → Game Setup → **Bots** |
| Menus | Main menu: Play Locally, System Link, Options. Xbox LIVE, Download Content and Main Menu are removed. On the split-screen sign-in, Square changes a player's name; Select Save Device is gone |
| Picture | 4K output, drawn at native 4K (1280×720 scaled 3×, so each of four players gets a whole 1080p view), antialiasing off. **Options → Display** sets the output (4K, 1440p, 1080p), the render resolution (4K down to 1080p) and antialiasing; changes apply the next time the game starts |
| Unlocks | Every player is rank 70 with everything unlocked: weapons, attachments, camos, perks, killstreaks, titles, emblems, Create a Class. `MW2_UNLOCK_ALL=0` in `.env` turns it off |
| Frame rate | 60 fps target, no frame generation. Measured results below |
| Controllers | One DualSense per signed-in PS5 user, up to four |
| Prompts | Xbox button icons and controller diagrams replaced with PlayStation ones |
| Saves | Ranks, stats and settings per player, kept across updates |
| Not included | Campaign, Spec Ops, online, LAN, DLC maps |

### Measured on the console

All runs are four players, 1920×1080, scripted controller input, no screen capture,
unless the row says otherwise.

| Run | Result |
|---|---|
| Rust, 5 minutes | 59.9 fps, 96.7% of frames within 17.5 ms, longest frame 69 ms |
| Rust then Terminal, 6 minutes, two full matches | 59.6 fps, 99% of frames within 21.5 ms |
| Highrise, two players | 59.8 fps |
| Derail, four players | about 56 fps: **below target** |
| Rust, four players, native 4K, antialiasing on | 60.0 fps, 99% of frames within 17.8 ms |
| Derail, four players, native 4K | 55.9 fps with antialiasing off (the default), 52.1 fps with it on |
| All 16 base maps in one 25-minute session | every map loaded and played, no crash, 57.8 fps average |
| 65-minute soak, Terminal, Rust, Estate, Afghan in one session | no crash, 57.9 fps average, 95% of frames within 21.4 ms, 99% within 25.5 ms, longest frame 172 ms, no audio drops |

### Known problems and untested things

- **Large maps do not hold 60 fps with three or four players.** Derail is the
  worst one measured. The cost is on the CPU side of the renderer, not the GPU.
- **Memory over long sessions is not characterised.** Free memory bottomed out at
  5.3 GB of 11.7 GB during the 65-minute soak, against about 7 GB in five-minute
  runs. Whether it keeps falling over several hours is unknown.
- **Four physical controllers have not been tested together.** One physical
  DualSense has been played as player 1. Players 2 to 4 were driven by test scripts.
- **Rumble and reconnecting a controller mid-match** are implemented and pass the
  host tests, but nobody has tried them on a console.
- **Changing a player's settings and reading them back after a restart** is untested.
  Ranks and stats are tested.
- **Other consoles and firmware versions** are untested.
- The Xbox button names in a few text strings may remain. Report any you see.
- **Bots beyond four players in split screen** come from raising the game's
  split-screen limit of four to 18 players, as CoD Xe does on a modded Xbox 360.
  Tested on a PC (8 players: two local players and six bots); on the console the
  menus, the Bots screen and bots in a match work. Three or four local players
  with a full map of bots are not tested on the console yet. If it
  misbehaves, `MW2_SPLITSCREEN_CLIENTS=4` puts the stock limit back.
- The Bots screen's Teams setting (Players vs Bots) is Bot Warfare's own and has
  not been played through.
- **Options → Display, the Square name screen and the unlocks** were tested on a PC.
  On the console only the 4K start has been checked (a 4K signal, drawn at 4K, no
  faults); the menus have not been tried there yet. On the console, builder 0.3.0's
  name screen saved the new name but the player card kept the old one until a
  restart; 0.3.1 fixes that (checked on a PC: card, sign-in screen and scoreboard).

## What you need

- A PS5 that already runs homebrew, with directory titles under `/data/homebrew`
  (for example etaHEN with ShadowMountPlus) and a way to copy files to it.
  This project does not help with any of that.
- An Xbox 360 disc of Modern Warfare 2 that you own, dumped to an ISO: the
  USA/Europe disc, version 1.0.557, the one upstream supports.
- A Windows or Linux x86-64 PC with about 14 GB free.
- One PS5 user signed in per controller.

## Building: the easy way

Download the **builder** for your system from the
[releases page](https://github.com/brendongl/mw2-ps5/releases), unpack it, and
start it: `Build MW2 for PS5` on Windows (double-click), `./build-mw2-ps5.sh`
on Linux. A page opens in your browser:

1. Choose your disc image.
2. Press **Build**. It takes 3 to 20 minutes depending on the computer, and
   carries on where it was if it is stopped.
3. Type your console's address and press **Send**, or copy the folder
   `output/PPSA93342` to `/data/homebrew` yourself.

Nothing has to be installed. The builder carries its own compilers and reads
the game from your disc image on your computer; it contains no game. It downloads
two things, each checked by SHA-256 before use: title update 6 (1.6 MB), the
patch the supported game version needs, from the same public archive at the
same pinned revision as upstream's launcher; and Bot Warfare 2.6.0 (3 MB), the
Xbox 360 build of the bot mod, from its release on GitHub. On Linux it needs a C
compiler (`sudo apt install gcc`).

What has been tested: a full build with the Linux builder inside a bare
Ubuntu 20.04 container, and a full build with the Windows builder under Wine,
whose result ran on the console. **The Windows builder has not been run on a
real Windows PC yet.** If it fails for you, open an issue and attach the log
the page offers. How the bundles are made is in
[builder/PACKAGING.md](builder/PACKAGING.md).

## Building by hand

For development, on Linux. The full walk-through is in
[ps5/BUILDING.md](ps5/BUILDING.md). In short:

```
git clone --recursive https://github.com/brendongl/mw2-ps5 && cd mw2-ps5
cargo +1.97.1 xtask recompile --title mp --release --iso <your.iso> --tu <TU6>
python3 ps5/bootstrap.py --unpinned --sdk-source <sdk> --vulkan-source <PS5_Vulkan> --radv-archive <libvulkan_radeon.ps5.a>
python3 ps5/build-sdl.py
python3 ps5/check-abi.py
python3 ps5/assets/build-prompts.py --out <fresh-directory>
python3 ps5/build.py
python3 ps5/stage.py --prompts-dir <that-directory>
```

The result is a folder named after the build. Copy it to the console as
`/data/homebrew/PPSA93342`. It holds your game data, so do not share it.

## Playing

- The app appears on the home screen as **MW2 Recompiled** once your homebrew
  loader has picked the folder up. ShadowMountPlus needs the icon the build
  now includes; if you installed an earlier build that had none, restart the
  loader or the console once so it tries again.
- Start the tile. Player 1 is the PS5 user who started it.
- Each further player signs in to their own PS5 user (a guest works) with
  their controller, then joins from the game's split-screen menu. Square there
  opens a keyboard to set that player's name (Cross types, Square deletes,
  Triangle switches case, Options saves, Circle cancels).
- Touchpad click is the Xbox **Back** button; Options is **Start**. Press both
  together for the game's own profile screen (the PS button belongs to the console).
- Saves, settings and logs live in `/data/mw2-ps5`. Replacing the app does not touch them.

## Reporting a problem

Open an issue using the template. Attach `/data/mw2-ps5/latest.log` and, after a
crash, `/data/mw2-ps5/faults.log`, and say which console model and firmware.
Never attach game files, your ISO or a built `eboot.bin`.

If the problem also happens in upstream's PC build, report it
[upstream](https://github.com/PaulCombal/mw2-recompiled/issues) instead.

## Legal

- **No game content is distributed here**: no executables, no assets, no
  recompiled game code, no title update. The build reads them from your own
  disc on your own machine. Do not post them in issues or pull requests.
- You need to own the game. Dumping your own disc and running homebrew on your
  own console may be restricted where you live; that is yours to check.
- The tools that redraw the button prompts generate original artwork and patch
  your own copy of the game's files locally. The patched files are game data too.
- This project is not affiliated with, endorsed by or supported by Activision,
  Infinity Ward, Sony Interactive Entertainment or Microsoft. All trademarks
  belong to their owners.
- No Sony SDK or other proprietary code is included. The build uses the public
  toolchains listed in [ps5/THIRD_PARTY.md](ps5/THIRD_PARTY.md).

## License and credits

GPL-3.0-only, the same as upstream. See [LICENSE](LICENSE).

- [PaulCombal/mw2-recompiled](https://github.com/PaulCombal/mw2-recompiled) and
  [XenonRecomp-rs](https://github.com/PaulCombal/XenonRecomp-rs): the game port itself.
- [mihawk-99/PS5_Vulkan](https://github.com/mihawk-99/PS5_Vulkan) and
  [PS5_Mesa](https://github.com/mihawk-99/PS5_Mesa): Vulkan (RADV) on the PS5.
- [ps5-payload-dev/sdk](https://github.com/ps5-payload-dev/sdk): the toolchain.
- [bystritskiy/speedbreaker-ps5](https://github.com/bystritskiy/speedbreaker-ps5):
  the SDL3 PS5 video and audio drivers this port's are adapted from.
- [rimidalv333/longshot-oberon](https://github.com/rimidalv333/longshot-oberon):
  the native link and startup approach.
- [elripalda/svr2011-ps5](https://github.com/elripalda/svr2011-ps5) and
  [neokuze/ps5-rust](https://github.com/neokuze/ps5-rust): references for
  four-user input and for Rust on the PS5.

Exact revisions are in [ps5/THIRD_PARTY.md](ps5/THIRD_PARTY.md).
