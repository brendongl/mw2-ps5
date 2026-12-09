# Building the PS5 port

You end up with a folder to copy to your own console. Nothing in it may be
shared: it contains the game data from your disc and code generated from it.

**Most people want the builder instead**: one download, no setup, Windows or
Linux. See "Building: the easy way" in the [README](../README.md). This page
is the manual route for people working on the port.

Everything below was done on Ubuntu 24.04, x86-64. Deeper notes on how the port
works are in [DEVELOPMENT.md](DEVELOPMENT.md).

## 1. What you need first

**The game.** An ISO of your own Xbox 360 Modern Warfare 2 disc, USA/Europe,
version 1.0.557, and title update 6. Upstream's
[docs/building.md](../docs/building.md) explains both, including how the build
checks them. Only the multiplayer executable is used here.

**Host packages.**

```
sudo apt install build-essential git cmake ninja-build clang-18 lld-18 llvm-18 \
                 python3 python3-pil libvulkan-dev
curl https://sh.rustup.rs -sSf | sh
rustup toolchain install 1.97.1 --component rust-src
```

Rust must be exactly 1.97.1. The build compiles the standard library for the
console from that version's source.

**The PS5 toolchain.** Three things, all public, none included here:

| What | Where | Used revision |
|---|---|---|
| Payload SDK | [ps5-payload-dev/sdk](https://github.com/ps5-payload-dev/sdk) | `b83202be73e930050e00de0f1b4d9ec46c0391bf` |
| PS5 Vulkan | [mihawk-99/PS5_Vulkan](https://github.com/mihawk-99/PS5_Vulkan) | `7f492b4c6f67a4e8c8c67a4272cfeef22abea9cc` |
| RADV for the PS5 | [mihawk-99/PS5_Mesa](https://github.com/mihawk-99/PS5_Mesa) | `0f86253f674c425052948eb3cb116c81e646a734` |

Follow PS5_Vulkan's own "Getting started" to fetch the SDK (`make deps`) and to
build RADV (`tools/build-radv.sh`). Before building RADV, apply
[patches/mesa-ps5-lock-fds.patch](patches/mesa-ps5-lock-fds.patch) to the Mesa
checkout. Without it the shader cache runs the title out of file descriptors.
The RADV build produces `libvulkan_radeon.ps5.a`.

> **Honest note.** This port has only been built and run with one exact set of
> toolchain files, pinned by digest in `dependencies.lock.json`. A toolchain you
> build yourself will not match those digests, which is why step 3 uses
> `--unpinned`. Building the toolchain from the public sources as described
> above has not been re-done from scratch by this project yet. If it does not
> work for you, open an issue and say where it stopped.

## 2. Get the source and generate the game code

```
git clone --recursive https://github.com/brendongl/mw2-ps5
cd mw2-ps5
CARGO_BUILD_JOBS=3 cargo +1.97.1 xtask recompile --title mp --release --iso /path/to/your.iso --tu /path/to/TU6
```

This extracts the game's files into `mw2/` and writes the recompiled code into
`ppc_mp_rs/`. Both are ignored by git. Keep them out of any fork you publish.

## 3. Prepare the dependencies

```
python3 ps5/bootstrap.py --unpinned \
    --sdk-source /path/to/ps5-payload-sdk \
    --vulkan-source /path/to/PS5_Vulkan \
    --radv-archive /path/to/libvulkan_radeon.ps5.a
python3 ps5/build-sdl.py
python3 ps5/check-abi.py
```

`bootstrap.py` copies the toolchain into `ps5/deps/` and leaves your originals
alone. `check-abi.py` compares 20 structure layouts between the SDK's C headers
and Rust's idea of them; every line must say `'match': True`. Stop if one does not.

## 4. Build the PlayStation prompts

```
python3 ps5/assets/build-prompts.py --out /absolute/path/to/a/new/empty/folder
```

This draws the PlayStation button icons and controller diagrams and patches
copies of three of your game's files with them. Your originals are not changed.
The output is game data: private.

## 5. Build and stage

```
python3 ps5/build.py
python3 ps5/stage.py --prompts-dir /absolute/path/to/that/folder
```

`stage.py` prints the finished folder, `ps5/dist/PPSA93342-<build>`. It checks
every file it copied against a manifest.

Optional, and worth doing the first time: `python3 ps5/build-spike.py` builds a
tiny separate app (PPSA93343) that only tests threads, files, timing and
networking on your console and writes `/data/mw2-ps5/probe.log`. If the game
does not start, run this first and include that log in your report.

## 6. Install

Copy the staged folder to the console as `/data/homebrew/PPSA93342`, keeping
its contents exactly as they are, and let your homebrew setup register it
(ShadowMountPlus picks up folders in `/data/homebrew`). About 7.3 GB.

The tile is called **MW2 Recompiled**. ShadowMountPlus will not add a tile for
a folder without `sce_sys/icon0.png`, and after two failed tries it ignores
that title until it is restarted. The build includes the icon
(`ps5/sce_sys/icon0.png`); if a folder from before 2026-12-09 is on your
console, replace it and restart the loader once.

To update later, replace `eboot.bin` (and anything else that changed) in that
folder. Never delete `/data/mw2-ps5`: that is where saves and settings live.

## 7. Settings

The defaults need no configuration. To change one, put `NAME=value` lines in
`/data/mw2-ps5/.env`. Upstream's [docs/switches.md](../docs/switches.md) lists
them. The ones this port sets by default:

| Setting | Default here | Meaning |
|---|---|---|
| `MW2_RENDER` | `960x540` | the game's own render size |
| `MW2_SCALE` | `2` | scaled to 1920×1080 |
| `MW2_FPS_LIMIT` | `60` | frames follow the display |
| `MW2_ARENA_MB` | `1536` | per-frame memory for the renderer; four views need more than the PC default |
| `MW2_MODS` | `ps5-prompts` | the PlayStation prompt files from step 4 |

## Testing without a console

```
python3 ps5/build-host.py --strict-memory
python3 ps5/test-host.py
```

These build a Linux version that runs the port's real memory code against
stand-ins for the console's calls, and run the controller, memory, file and
frame-statistics tests. They say nothing about speed on a PS5.
