# Source and dependency provenance

The port additions are GPL-3.0-only, compatible with the upstream MW2 runtime's
GPL-3.0-only license. Preserve the upstream LICENSE. Generated game code, disc
content and title-update files are private inputs and are not source deliverables.

- MW2: PaulCombal/mw2-recompiled, cea159bb9467b3dfe39d7675d7b94d1285465030.
  XenonRecomp-rs submodule: 64cecfb663653ec4c73643e5ccc9aeb3bed0bf2a.
- PS5 link/startup approach: rimidalv333/longshot-oberon. `tools/link.py` is adapted from its GPL-3.0-or-later
  `ps5/tools/link.sh` and `link.py`; the combined work uses GPLv3. Original headers remain in dependencies.
  The one-click builder (`builder/`) follows the shape of its bundled-toolchain builder (`build.cmd`, `build.sh`);
  the Windows `ps5-native-tool.exe` and the trimmed LLVM and Python the builder ships come from its release.
- Builder window typeface: Archivo (Omnibus-Type), SIL Open Font License 1.1, `builder/ui/fonts/Archivo-OFL.txt`.
  The home-screen icon (`ps5/sce_sys/icon0.png`) is original artwork drawn by `ps5/sce_sys/make-icon.py`; its
  letters are outlines of the same typeface.
- PS5 SDL3 driver and patching approach: bystritskiy/speedbreaker-ps5,
  80676e487d8f06e43ee18067c2ed7760d3928f34. Vulkan glue declares MIT;
  audio driver declares zlib (SDL's license). `native/mmap.cpp` and pad API/test
  definitions derive from its GPL-3.0-or-later port. The pad implementation was
  rewritten for four stable users/virtual IDs and failure recovery.
- Four-user reference: elripalda/svr2011-ps5 branch rexglue-ps5-svr2008,
  c09db52314a0a3388c0e4cc54458e08c476ba10d. No entire runtime copied.
- Rust target reference: neokuze/ps5-rust,
  19a6ac08d22ca997f8938ab592dbe74751aa7e45. This build uses a private copy of
  Rust 1.97.1 std source with a single FreeBSD11 inode-width cast; it does not
  use that project's payload runtime or silently install a different nightly.
- PS5 Vulkan: mihawk-99/PS5_Vulkan,
  7f492b4c6f67a4e8c8c67a4272cfeef22abea9cc (GPL-3.0-or-later).
- RADV: mihawk-99/PS5_Mesa,
  0f86253f674c425052948eb3cb116c81e646a734, plus the PS5 cache lock-descriptor
  patch in `patches/mesa-ps5-lock-fds.patch`. Mesa source files retain their
  licenses. Upstream archive provenance is retained in the private dependency;
  its old digest describes the unpatched archive. `dependencies.lock.json`
  gives the actual patched archive digest used here.
- Bots: Bot Warfare (ineedbots/iw4_bot_warfare), the Xbox 360 build codxenon/iw4-bot-warfare-xenon
  v2.6.0-xenon. Not in this repository or in the builder: the builder downloads the release's
  `iw4bw-2.6.0-xenon.zip` on the user's machine, checks its SHA-256 and replaces its `mp.cfg` with
  `ps5/assets/bot_warfare-mp.cfg`.
- Split screen's client limit: the three instructions and the `SV_SpawnServer` step are those of
  michaeloliverx/codxe (GPL-3.0), `src/game/iw4/mp_tu6/components/patches.cpp`,
  `SetSplitscreenClientLimits`; here they change the recompiled code (`xtask/src/patch_generated.rs`)
  and a hook (`src/hooks/split_screen_clients.rs`) instead of the running executable.
- Payload SDK: ps5-payload-dev/sdk. The copy used was a prebuilt artifact; RADV's
  build provenance names
  b83202be73e930050e00de0f1b4d9ec46c0391bf; the SDK itself had no Git metadata.
  Do not infer a clean checkout from that statement. The lock pins all 2,855
  SDK artifact files, including PS5-specific ucontext and platform headers.
- SDL 3.4.18: sdl3-src crate, zlib; SDL Git release reference
  829a65d769d935c4852f8159e964312c0957260a. Bootstrap checks pristine inputs
  before applying the PS5 changes.
- Rust, libc and Cargo dependencies retain their upstream licenses. Cargo.lock
  pins their package versions/checksums; libc is deliberately 0.2.185 with its
  FreeBSD11 ABI switch.

No SDK binary, libc module, game executable, generated game source or copyrighted
asset is included in this port's source patch. A private staged application does
contain the owner's game data and must not be published as the source release.
