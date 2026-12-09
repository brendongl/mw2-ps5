# PS5 port: development notes

How the port is put together and how it was brought up on hardware. To build
it, read [BUILDING.md](BUILDING.md); for current status, the top-level README.
This file is a working log: later sections supersede earlier ones.

This builds a native PS5 BigApp, not a Linux application. Offline multiplayer is
the scope; campaign, online play, new textures, ultrawide and frame generation
are outside it.

## Build inputs

Start from upstream cea159bb9467b3dfe39d7675d7b94d1285465030 and apply this branch.
Use recursive submodules and Rust **1.97.1** plus `rust-src`, Clang/LLVM18, CMake,
Ninja and Python3. The upstream generated-code union regression must pass on that
compiler. All large/private inputs live under ignored directories.

`bootstrap.py` accepts `--sdk-source`, `--vulkan-source` and `--radv-archive` for
first setup: the payload SDK, a PS5_Vulkan checkout and the RADV archive built
with `patches/mesa-ps5-lock-fds.patch` (BUILDING.md says where they come from). It copies them privately, verifies the
file hashes in `dependencies.lock.json`, and never updates the originals.
Subsequent `python3 ps5/bootstrap.py` runs verify the private copies. It also
copies Rust privately and fixes std's FreeBSD11 `dirent.d_fileno` width. If the
pinned dependencies are unavailable, that is a build prerequisite, not a reason
to claim hardware is the blocker. See THIRD_PARTY.md for source identity limits.

Generate the owned MP TU6 input using upstream's tool:

```
CARGO_BUILD_JOBS=3 cargo +1.97.1 xtask recompile --title mp --release --iso <owned.iso> --tu <TU6>
python3 ps5/bootstrap.py --sdk-source <sdk> --vulkan-source <PS5_Vulkan> --radv-archive <patched.a>
python3 ps5/build-sdl.py
python3 ps5/check-abi.py
python3 ps5/build-spike.py
python3 ps5/build.py
python3 ps5/check-artifact.py
python3 ps5/assets/build-prompts.py --out <fresh-directory>
python3 ps5/stage.py --prompts-dir <fresh-directory>
```

The builder uses an isolated Rust std source root, `RUST_LIBC_UNSTABLE_FREEBSD_VERSION=11`,
a custom FreeBSD target with emulated TLS, native C startup and static RADV/SDL.
A copied archive's FBSD_1.0 filesystem symbols are normalized to the SDK's
unversioned FreeBSD11 ABI. Do not normalize newer FreeBSD layouts this way.
The 20 static ABI comparisons gate the layout choice; runtime behavior still
requires the separate ABI probe on a PS5.

The app is PPSA93342; the std/ABI probe is PPSA93343. The stage command creates a
new digest-named private app directory with game content and a full manifest.
It refuses stale source/image inputs and verifies every copied file. It does not
install, deploy, produce a retail package or publish anything. Preserve the native
ELF and map beside each SELF for offline fault-address analysis.

## Host verification

```
python3 ps5/build-host.py --strict-memory
python3 ps5/test-host.py
python3 ps5/run-host.py --label rust-smoke --seconds 60
```

The host builder uses a headless SDL and the host's software Vulkan driver.
`ps5-host-memory` runs **actual native/memory.c** through Linux stand-ins for SDK
allocation calls. Only explicitly committed guest regions are accessible; the
physical bank is shared at both guest aliases. This caught an unbacked startup
import read at 0x10193 that ordinary Linux overcommit concealed. The low16MiB
compatibility region now covers upstream's null/import/pseudo-handle accesses;
GPU/XMA MMIO is backed separately. Unused guest address ranges remain inaccessible.

The test runner uses fresh temporary directories. It exercises four stable pads
through real SDL and mocked ScePad/UserService under ASan/UBSan; memory rollback
and GPU permission preservation; and actual Rust write-watch code with real host
VM aliases/faults at16KiB. These tests do not establish console API behavior.
The host run helper captures logs and PNM frames; its software-renderer timings
are not a prediction of PS5 performance.

## Runtime layout

- Immutable content: `/app0/default_mp.xex` and `/app0/game`.
- Persistent profiles/settings/logs: `/data/mw2-ps5`; saves below `saves/`.
  Replacing the app must leave this directory alone.
- Defaults: Options > Display's choices from `/data/mw2-ps5/display.txt` (none saved:
  MW2_PS5_OUTPUT=3840x2160, MW2_RENDER=1280x720, MW2_SCALE=3, MW2_NO_MSAA=1;
  src/runtime/display.rs), then 60fps cap, fullscreen, offline, 1536MiB frame arena,
  MW2_UNLOCK_ALL=1 and the `ps5-prompts` and `bot_warfare` mods (ps5/native/boot.c).
  `/data/mw2-ps5/.env` overrides any of them before workers start.
  Network selection is forced offline for this build.
- Native titles on FW12.20 reject `chdir`; state paths are absolute.
  `startup.log` records native setup before the Rust log opens.
- `latest.log` contains build/runtime and device capability reports. `faults.log`
  records bounded signal/code/address/RIP/RSP/entry-anchor/build-ID lines without allocator or stdio
  locks in the handler. `probe.log` contains the separate ABI probe's outcome.
- Four logged-in PS5 users are assigned stable SDL virtual slots. A disconnected
  pad returns neutral input and reconnects to its slot; removing one does not
  renumber the others. Touchpad click maps Back, Options maps Start. Back+Start
  opens the inherited profile/guide screen because the PS button is reserved.
- MW2 profiles are local to this installation and chosen in the inherited sign-in
  screen. They are not PSN profiles and do not upload saves. Players2–4 sign in
  each launch, while their ranks/settings remain in the saved profile files.

## First console gates

1. Run the ABI probe: threads, TLS, condvar deadlines, timing, file metadata,
   directory entries, errno and persistent readback must pass.
2. Launch the full app and inspect startup feature/limit logs, VideoOut mode,
   16KiB faults, audio and four users. Stop on faults; symbolize against the exact
   ELF/map. `python3 ps5/decode-fault.py --build-dir <exact-build> --log <faults.log>`
   verifies SELF/ELF hashes and the build ID, removes the application's load bias,
   then resolves the PC. A PC outside app code needs the system-module map.
   Do not substitute a link-success claim for these checks.
3. Join1→4 normally; play a match, unplug/reconnect every pad, finish and relaunch.
   Check profile identities/settings and preserve the save directory.
4. Measure warmed/cold1080p four-player combat on representative maps. Record
   actual render/present counts, CPU/GPU timing and p95/p99 frame times. Then
   complete all base-map coverage and the one-hour soak in the parent TASKS.md.

No frame generation, dynamic resolution or silent quality reduction is enabled.

For bounded hardware diagnostics, `build.py --diagnostics` enables the upstream
run deadline, engine/file/frame traces and a native wait-record watchdog. These
71-hook builds are distinguished from64-hook release builds in provenance.
The watchdog reports guest kernel/predicate waits and optionally captures native
PC/registers plus bounded stack words with SIGUSR2. These are symbolizable
candidates, not unwound backtraces; hardware/decode-samples.py checks the exact build.


### Reactive diagnostic input

Diagnostics builds alone accept `MW2_INPUT_FILE=/data/mw2-ps5/test-input.txt`.
Upload a UTF-8 file with three lines: an increasing unsigned sequence number,
a normal `MW2_INPUT_SCRIPT` body with times relative to acceptance, and
`END <same sequence>`. The log acknowledges each accepted/rejected sequence;
duplicate/older sequences do not replay. Partial uploads without the matching
footer are ignored. Files are capped at8KiB,128events perupdate,1024queued events,
60s relative delay and30s holds; polling is limited to10Hz. Use a fresh file, or archive/remove the old inbox before each launch: a new
process starts at sequence0 and would otherwise replay the previous file.
This controls diagnostic gamepads inside the runtime; it is not proof that
physical DualSense input works. Release builds do not poll the file.

ScePad samples marked0x80000000 are system-intercepted. The bridge preserves
slot/connection identity but neutralizes buttons, sticks and triggers until the
system returns control. The realSDL mocked-native regression covers this along
with offscreen-window focus, disconnects, reconnects and rumble isolation.

For menu automation, verify a global-menu transition before sending simultaneous
presses for allfour clients; otherwise later presses may operate the next menu.
Frame reports now include nearest-rank p50/p95/p99 upperbounds at0.1ms resolution.
An infinite bound means that percentile exceeds999.9ms; it is not clamped.

MVP staging requires `--prompts-dir` pointing to a verified private output of
`ps5/assets/build-prompts.py`. It packages all three modified fastfiles under
`mods/ps5-prompts`; original game assets remain unchanged. Staging verifies
input/output hashes, but does not certify native icon or performance acceptance.
