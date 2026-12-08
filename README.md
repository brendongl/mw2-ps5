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
| Mode | Offline multiplayer, 1 to 4 players in split screen |
| Picture | 1920×1080 output; the game renders at 960×540 and is scaled 2×, upstream's 1080p preset |
| Frame rate | 60 fps target, no frame generation. Measured results below |
| Controllers | One DualSense per signed-in PS5 user, up to four |
| Prompts | Xbox button icons and controller diagrams replaced with PlayStation ones |
| Saves | Ranks, stats and settings per player, kept across updates |
| Not included | Campaign, Spec Ops, online, LAN, bots, DLC maps |

### Measured on the console

All runs are four players, 1920×1080, scripted controller input, no screen capture.

| Run | Result |
|---|---|
| Rust, 5 minutes | 59.9 fps, 96.7% of frames within 17.5 ms, longest frame 69 ms |
| Rust then Terminal, 6 minutes, two full matches | 59.6 fps, 99% of frames within 21.5 ms |
| Highrise, two players | 59.8 fps |
| Derail, four players | about 56 fps: **below target** |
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

## What you need

- A PS5 that already runs homebrew, with directory titles under `/data/homebrew`
  (for example etaHEN with ShadowMountPlus) and a way to copy files to it.
  This project does not help with any of that.
- An Xbox 360 disc of Modern Warfare 2 that you own, dumped to an ISO: the
  USA/Europe disc, version 1.0.557, the one upstream supports.
- Title update 6 for that disc.
- A Linux x86-64 PC with about 30 GB free.
- One PS5 user signed in per controller.

## Building

The full walk-through is in [ps5/BUILDING.md](ps5/BUILDING.md). In short:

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

- Start the tile. Player 1 is the PS5 user who started it.
- Each further player signs in to their own PS5 user (a guest works) with
  their controller, then joins from the game's split-screen menu.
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
