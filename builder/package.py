#!/usr/bin/env python3
"""Assemble the builder bundle for one host system. Maintainers only; runs on Linux.

    python3 builder/package.py --os linux|windows --inputs inputs.json --out DIR [--dirty] [--archive]

The bundle is this repository's source plus every tool the build needs, already built
for the host, so a player's machine needs nothing installed. It holds no game content:
this script copies only tracked source files and toolchains, and refuses a tree whose
tracked files include game data.

inputs.json names where the host tools are on the packaging machine (builder/PACKAGING.md
says how each is made):

    {"hosttools": {"linux": DIR, "windows": DIR},   xtask, ps5_prompts, ps5_menus, XenonRecomp, XenonAnalyse, ps5-native-tool
     "llvm": {"linux": DIR, "windows": DIR},        LLVM 18.1.8: bin/clang, ld.lld, llvm-ar, llvm-nm, llvm-objcopy, lib/clang
     "python": {"linux": DIR, "windows": DIR},      CPython 3.12 (python-build-standalone) with Pillow
     "rust": {"linux": DIR, "windows": DIR},        Rust 1.97.1: rustc, cargo, the host's std (and rust-mingw on Windows)
     "vendor": DIR,                                 cargo vendor --locked --versioned-dirs
     "font": FILE}                                  DejaVuSans-Bold.ttf
"""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
P = ROOT / "ps5"
VERSION = (HERE / "VERSION").read_text().strip()
GAME_SUFFIXES = {".xex", ".xexp", ".pe", ".iso", ".ff", ".pak", ".bik", ".iwd"}
PYTHON_DROP = ("numpy", "capstone", "unicorn", "zstandard", "lz4", "fontTools", "fonttools", "astc_encoder",
               "astc_encoder_py", "archspec", "texture2ddecoder", "pip", "setuptools", "wheel")
LLVM_KEEP = ("clang", "ld.lld", "llvm-ar", "llvm-nm", "llvm-objcopy")
RUST_DROP = ("share", "libexec", "etc", "bin/rustdoc", "bin/rustdoc.exe", "bin/rust-gdb", "bin/rust-gdbgui", "bin/rust-lldb",
             "lib/rustlib/x86_64-unknown-linux-gnu/bin/wasm-component-ld", "lib/rustlib/x86_64-pc-windows-gnu/bin/wasm-component-ld.exe",
             "lib/rustlib/multirust-channel-manifest.toml")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def copy(source, dest, ignore=None):
    source, dest = pathlib.Path(source), pathlib.Path(dest)
    if source.is_dir():
        shutil.copytree(source, dest, symlinks=True, ignore=ignore, dirs_exist_ok=True)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def source_tree(dest, dirty):
    names = [name for name in git("ls-files", "-z", "-c", *(["-o", "--exclude-standard"] if dirty else [])).split("\0") if name]
    if not dirty and git("status", "--porcelain", "--untracked-files=no").strip():
        raise SystemExit("uncommitted changes: commit them, or pass --dirty for a test bundle")
    game = [name for name in names if pathlib.Path(name).suffix.lower() in GAME_SUFFIXES]
    if game:
        raise SystemExit("refusing to pack game data: " + ", ".join(game[:5]))
    names = sorted(name for name in names if (ROOT / name).is_file() and not name.startswith("XenonRecomp-rs"))
    for name in names:
        copy(ROOT / name, dest / name)
    # The files of the recompiler's source its run reads (the context's layout and
    # the runtime it writes into the generated tree), and its licence.
    for name in ("XenonUtils/ppc_context.h", "XenonUtils/rust", "LICENSE.md"):
        copy(ROOT / "XenonRecomp-rs" / name, dest / "XenonRecomp-rs" / name)
    recompiler = git("-C", "XenonRecomp-rs", "rev-parse", "HEAD").strip()
    commit = git("rev-parse", "HEAD").strip() + ("-dirty" if dirty else "")
    (dest / "ps5/bundle.json").write_text(json.dumps(
        {"version": VERSION, "commit": commit, "recompiler": recompiler, "files": names}, indent=1) + "\n")
    return commit, recompiler


def tools_tree(dest, system, inputs):
    windows = system == "windows"
    exe = ".exe" if windows else ""
    # Rust: the compiler, cargo, the host's std, and the patched source of std the
    # PS5's own std is built from (ps5/bootstrap.py makes the patch).
    copy(inputs["rust"][system], dest / "rust")
    for name in RUST_DROP:
        target = dest / "rust" / name
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
    source = P / "deps/rust-1.97.1/lib/rustlib/src"
    if not (dest / "rust/lib/rustlib/src").exists():
        copy(source, dest / "rust/lib/rustlib/src")
    patched = dest / "rust/lib/rustlib/src/rust/library/std/src/sys/fs/unix.rs"
    if "d_ino: (*entry_ptr).d_fileno as u64," not in patched.read_text():
        raise SystemExit("the Rust source in the bundle lacks the std patch (ps5/bootstrap.py)")
    # LLVM: only what the build runs, and clang's own headers and builtins.
    for name in LLVM_KEEP:
        copy(pathlib.Path(inputs["llvm"][system]) / "bin" / (name + exe), dest / "llvm/bin" / (name + exe))
    if windows:
        for dll in pathlib.Path(inputs["llvm"][system], "bin").glob("*.dll"):
            copy(dll, dest / "llvm/bin" / dll.name)
    else:
        copy(pathlib.Path(inputs["llvm"][system]) / "lib", dest / "llvm/lib", ignore=shutil.ignore_patterns("clang"))
    copy(pathlib.Path(inputs["llvm"][system]) / "lib/clang", dest / "llvm/lib/clang")
    for name in ("LICENSE.TXT", "SOURCE.txt"):
        if pathlib.Path(inputs["llvm"][system], name).is_file():
            copy(pathlib.Path(inputs["llvm"][system]) / name, dest / "llvm" / name)
    # Python, with Pillow for the prompt artwork.
    copy(inputs["python"][system], dest / "python",
         ignore=lambda folder, names: [name for name in names if name.split("-")[0].split(".")[0] in PYTHON_DROP
                                       or name in ("__pycache__", "SOURCE.txt", "idlelib", "test", "ensurepip")])
    # The PS5 side: SDK, the Vulkan driver and its link recipe's inputs, SDL.
    copy(P / "deps/ps5-payload-sdk", dest / "ps5-payload-sdk")
    vulkan = P / "deps/PS5_Vulkan"
    for name in ("LICENSE", "README.md", "REVISION", "runtime", "vendor", "tooling/native", "tooling/psbc",
                 ".deps/native/radv-release"):
        copy(vulkan / name, dest / "PS5_Vulkan" / name)
    copy(P / "deps/sdl-install/lib/libSDL3.a", dest / "sdl-install/lib/libSDL3.a")
    copy(P / "deps/sdl-install/include", dest / "sdl-install/include")
    copy(P / "deps/SDL/src/video/khronos", dest / "sdl-install/khronos")
    copy(P / "deps/SDL/LICENSE.txt", dest / "sdl-install/LICENSE.txt")
    # The host tools.
    for name in ("xtask", "ps5_prompts", "ps5_menus", "XenonRecomp", "XenonAnalyse", "ps5-native-tool"):
        copy(pathlib.Path(inputs["hosttools"][system]) / (name + exe), dest / "bin" / (name + exe))
        if not windows:
            os.chmod(dest / "bin" / name, 0o755)
    copy(inputs["vendor"], dest / "vendor")
    merge_std_vendor(dest / "rust/lib/rustlib/src/rust/library/vendor", dest / "vendor")
    copy(inputs["font"], dest / "fonts/DejaVuSans-Bold.ttf")
    copy(HERE / "notices/DejaVu-LICENSE.txt", dest / "fonts/LICENSE.txt")


def crate_id(folder):
    name = version = None
    inside = False
    for line in (folder / "Cargo.toml").read_text().splitlines():
        line = line.strip()
        if line.startswith("["):
            if name and version:
                break
            inside = line == "[package]"
        elif inside and line.startswith("name ="):
            name = line.split("=", 1)[1].strip().strip('"')
        elif inside and line.startswith("version ="):
            version = line.split("=", 1)[1].strip().strip('"')
    return name, version


def merge_std_vendor(std_vendor, vendor):
    """The crates std itself is built from (rust-src ships them vendored) go into the
    same folder: with crates.io replaced by a folder, cargo looks for them there too."""
    have = {crate_id(folder) for folder in vendor.iterdir() if (folder / "Cargo.toml").is_file()}
    for folder in sorted(std_vendor.iterdir()):
        if (folder / "Cargo.toml").is_file() and crate_id(folder) not in have:
            copy(folder, vendor / ("std-" + folder.name))


def manifest(tools, commit, system):
    files = {}
    for file in sorted(tools.rglob("*")):
        if file.is_file() and not file.is_symlink() and file != tools / "manifest.json":
            files[file.relative_to(tools).as_posix()] = file.stat().st_size
    listing = {"version": VERSION, "system": system, "commit": commit, "packed": time.strftime("%Y-%m-%d"), "files": files}
    (tools / "manifest.json").write_text(json.dumps(listing, indent=0) + "\n")
    return len(files), sum(files.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--os", choices=("linux", "windows"), required=True)
    parser.add_argument("--inputs", type=pathlib.Path, required=True)
    parser.add_argument("--out", type=pathlib.Path, required=True, help="a folder to make the bundle in")
    parser.add_argument("--dirty", action="store_true", help="pack the working tree as it is (test bundles only)")
    parser.add_argument("--archive", action="store_true", help="also write the .zip (Windows) or .tar.xz (Linux)")
    args = parser.parse_args()
    inputs = json.loads(args.inputs.read_text())
    name = "mw2-ps5-builder-%s-%s" % (VERSION, args.os)
    bundle = args.out.resolve() / name
    if bundle.exists():
        raise SystemExit("already there: %s" % bundle)
    commit, recompiler = source_tree(bundle / "app/source", args.dirty)
    tools_tree(bundle / "app/tools", args.os, inputs)
    notices = (HERE / "notices/THIRD-PARTY.txt").read_text().replace("@RECOMPILER@", recompiler).replace("@COMMIT@", commit)
    (bundle / "app/tools/THIRD-PARTY.txt").write_text(notices)
    copy(ROOT / "LICENSE", bundle / "LICENSE.txt")
    copy(HERE / "notices/README.txt", bundle / "README.txt")
    if args.os == "windows":
        launcher = bundle / "Build MW2 for PS5.cmd"
        launcher.write_bytes((HERE / "launchers/windows.cmd").read_text().replace("\r\n", "\n").replace("\n", "\r\n").encode())
    else:
        launcher = bundle / "build-mw2-ps5.sh"
        copy(HERE / "launchers/linux.sh", launcher)
        os.chmod(launcher, 0o755)
    count, size = manifest(bundle / "app/tools", commit, args.os)
    print("%s: %d tool files, %.0f MB, source %s" % (bundle, count, size / 1e6, commit[:12]))
    if args.archive:
        if args.os == "windows":
            archive = bundle.parent / (name + ".zip")
            import zipfile
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as packed:
                for file in sorted(bundle.rglob("*")):
                    if file.is_file():
                        packed.write(file, pathlib.Path(name, file.relative_to(bundle)).as_posix())
        else:
            archive = bundle.parent / (name + ".tar.xz")
            subprocess.run(["tar", "--owner=0", "--group=0", "-I", "xz -T0 -6", "-cf", archive.name, name], cwd=bundle.parent,
                           check=True)
        print("%s: %.0f MB, sha256 %s" % (archive, archive.stat().st_size / 1e6, sha256(archive)))


if __name__ == "__main__":
    sys.exit(main())
