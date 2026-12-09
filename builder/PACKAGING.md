# How the builder bundles are made

The builder is this repository plus every tool the build needs, already built for
the player's system. `builder/package.py` assembles it. It runs on Linux and makes
both the Linux and the Windows bundle. A bundle never contains game data: the
packer copies tracked source files and toolchains only, and stops if a tracked file
has a game file's extension.

## What a bundle is

```
mw2-ps5-builder-<version>-<system>/
  Build MW2 for PS5.cmd | build-mw2-ps5.sh   the launcher
  README.txt  LICENSE.txt
  app/source/     this repository at the packed commit, plus ps5/bundle.json
  app/tools/      compilers and libraries (THIRD-PARTY.txt lists each and its source)
  app/work/       made by the build: log, title update, caches
  output/         made by the build: PPSA93342, the app folder
```

`builder/app.py` is the window (a local page on 127.0.0.1). `builder/pipeline.py`
is the build itself and can be run alone: `--no-window --iso <image>`. The build
scripts under `ps5/` take the bundle's tools when `MW2_PS5_TOOLS` names them
(`ps5/toolchain.py`), and the development tree's otherwise.

## The inputs

`package.py --inputs inputs.json` takes a file that says where each part is on the
packing machine:

| Key | What | How it is made |
|---|---|---|
| `hosttools.linux` | `xtask`, `ps5_prompts`, `ps5_menus`, `XenonRecomp`, `XenonAnalyse`, `ps5-native-tool` | below |
| `hosttools.windows` | the same as `.exe` | below |
| `llvm.linux`, `llvm.windows` | LLVM 18.1.8: `bin/clang`, `ld.lld`, `llvm-ar`, `llvm-nm`, `llvm-objcopy`, `lib/clang` | the official release, trimmed. Linux needs `lib/libtinfo.so.5` beside it: take Ubuntu 18.04's (`libtinfo5` 6.1), which runs on glibc 2.27 and later |
| `python.linux`, `python.windows` | CPython 3.12 with Pillow | python-build-standalone `install_only`, `pip install pillow`. On Windows add a `sitecustomize.py` that writes text files with LF endings |
| `rust.linux` | Rust 1.97.1 with `rust-src` | `ps5/deps/rust-1.97.1` (made by `ps5/bootstrap.py`, std patch applied) |
| `rust.windows` | Rust 1.97.1 for `x86_64-pc-windows-gnu` | the standalone installer's `rustc`, `rust-std`, `rust-mingw` and `cargo` folders merged into one. `rust-src` is copied from the Linux one |
| `vendor` | the crates.io crates | `cargo +1.97.1 vendor --locked --versioned-dirs <dir>` |
| `font` | DejaVuSans-Bold.ttf | the system's |

The PS5 side (payload SDK, PS5_Vulkan with RADV, SDL) comes from `ps5/deps`, the
same files a development build uses.

### Host tools

Static, so they run on any distribution and need no runtime on Windows:

```
# Rust tools (rustup target add x86_64-unknown-linux-musl x86_64-pc-windows-gnullvm --toolchain 1.97.1)
cd xtask && cargo +1.97.1 build --release --target x86_64-unknown-linux-musl
LIBRARY_PATH=<dir with an empty libvulkan.a> \
  cargo +1.97.1 build --release -p mw2-mapport --example ps5_prompts --example ps5_menus \
  --target x86_64-unknown-linux-musl
# and all three again with --target x86_64-pc-windows-gnullvm
#   --config "target.x86_64-pc-windows-gnullvm.linker='<llvm-mingw>/bin/x86_64-w64-mingw32-clang'"

# The recompiler
cmake -B out-linux -S XenonRecomp-rs -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=clang-18 -DCMAKE_CXX_COMPILER=clang++-18 -DCMAKE_EXE_LINKER_FLAGS=-static
cmake -B out-win -S XenonRecomp-rs -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE=$PWD/cmake/mingw-w64.cmake -DLLVM_MINGW=<llvm-mingw> \
  -DCMAKE_EXE_LINKER_FLAGS=-static -DCMAKE_CXX_FLAGS="-include cstdlib -I<dir with Windows.h that includes windows.h>"
cmake --build out-linux --target XenonRecomp XenonAnalyse   # and out-win

# The title converter
cd ps5/deps/PS5_Vulkan/tooling/native
clang++-18 -std=c++20 -O2 native_app_builder.cpp elf_object.cpp sce_module_writer.cpp self_container.cpp -lz -static \
  -o ps5-native-tool
```

The Windows `ps5-native-tool.exe` is the one from Longshot Oberon's release, built
from the same PS5_Vulkan revision. Both converters were checked against each other:
from the same linked ELF they write the same `eboot.bin`, byte for byte.

## Packing and checking

```
python3 builder/package.py --os linux   --inputs inputs.json --out <dir> --archive
python3 builder/package.py --os windows --inputs inputs.json --out <dir> --archive
```

Before a release, build once from each archive with a real disc image:

- Linux: unpack in a container that has only `gcc` (Ubuntu 20.04 was used), run
  `./build-mw2-ps5.sh --no-window --iso <image>`.
- Windows: on Windows, or under Wine from a short drive path.
- Put one result on a console and start it.

The two systems do not produce the same `eboot.bin` bytes: file paths and the
compiler's host name end up in it. The generated Rust source and the prompt files
are identical between them.
