#!/usr/bin/env python3
"""Link the native title and lay out its folder. No game content is copied here.

    python3 ps5/tools/link.py BUILD_DIR INPUT [INPUT ...]

Adapted from Longshot Oberon's ps5/tools/link.py and link.sh (GPL-3.0-or-later), with
PS5_Vulkan's tools/radv-link.sh recipe and the payload SDK's prospero-lld and
prospero-clang18 wrappers folded in, so the same steps run on Linux and on Windows
without a shell. Lists are sorted by code point, as `sort` does under LC_ALL=C.
"""
import hashlib
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import toolchain  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
HEAP = ("malloc calloc realloc free posix_memalign aligned_alloc memalign malloc_usable_size reallocf reallocarray getline "
        "getdelim").split()
PLATFORM = ("qsort_r mkstemps openlog popen pclose open_memstream __xuname __assert __memset_chk regcomp regexec regfree "
            "regerror localtime_r newlocale freelocale strtod_l strtof_l dladdr utimensat localeconv_l strtoll_l strtoull_l "
            "strtold_l snprintf_l sscanf_l asprintf_l strcoll_l strxfrm_l strftime_l wcscoll_l wcsxfrm_l btowc_l wctob_l "
            "iswctype_l mbrlen_l mbrtowc_l mbsrtowcs_l mbsnrtowcs_l wcrtomb_l wcsnrtombs_l mbtowc_l ___mb_cur_max_l "
            "___runetype_l ___tolower_l ___toupper_l __runes_for_locale catopen catgets catclose backtrace "
            "backtrace_symbols_fd __cxa_thread_atexit_impl").split()
PLATFORM_LIBC = ("arc4random arc4random_buf arc4random_uniform gmtime_r statvfs fstatvfs futimens clock_nanosleep "
                 "getaddrinfo freeaddrinfo if_nameindex if_freenameindex opendir fdopendir readdir rewinddir dirfd closedir "
                 "nl_langinfo nl_langinfo_l getpwuid_r posix_fallocate access openat unlinkat fchmodat fstatat mkdirat "
                 "renameat memfd_create").split()
OPTIONAL = ("strcasestr", "mkstemp", "readlink", "link", "symlink")


def die(message, code=1):
    print("link.py: " + message, file=sys.stderr, flush=True)
    sys.exit(code)


def run(command, capture=False):
    command = [str(part) for part in command]
    result = subprocess.run(command, capture_output=capture, text=capture)
    if result.returncode:
        if capture:
            sys.stderr.write((result.stdout or "") + (result.stderr or ""))
        die("failed (%d): %s" % (result.returncode, " ".join(command[:6]) + (" ..." if len(command) > 6 else "")), 2)
    return result.stdout if capture else None


def code_points(values):
    return sorted(values, key=lambda value: str(value).encode())


def main():
    if len(sys.argv) < 3:
        die("usage: link.py BUILD_DIR INPUT [INPUT ...]", 2)
    work = pathlib.Path(sys.argv[1])
    inputs = [pathlib.Path(value) for value in sys.argv[2:]]
    sdk, vulkan = toolchain.SDK, toolchain.VULKAN
    archive = pathlib.Path(os.environ.get("RADV_ARCHIVE") or vulkan / ".deps/native/radv-release/lib/libvulkan_radeon.ps5.a")
    lld, nm, tool = toolchain.llvm("ld.lld"), toolchain.llvm("llvm-nm"), toolchain.NATIVE_TOOL
    native = vulkan / "tooling/native"
    param = pathlib.Path(os.environ.get("PS5_PARAM") or ROOT / "ps5/param.json")
    lib = sdk / "target/lib"
    platform = lib / "libps5platform.a"
    builtins = pathlib.Path(run([*toolchain.CLANG, "--print-resource-dir"], capture=True).strip()) \
        / "lib/linux/libclang_rt.builtins-x86_64.a"
    for file in (archive, tool, param, lld, nm, vulkan / "runtime/libc.prx", platform, lib / "libc++.a", lib / "libc++abi.a",
                 lib / "libunwind.a", builtins, *inputs):
        if not pathlib.Path(file).exists():
            die("missing: %s" % file, 2)
    obj, stubs = work / "link/obj", work / "link/stubs"
    obj.mkdir(parents=True, exist_ok=True)
    stubs.mkdir(parents=True, exist_ok=True)

    # The payload SDK's prospero-lld: -pie and its linker script unless the call says
    # otherwise, and its fixed options around the call's.
    def prospero_lld(args):
        args = [str(arg) for arg in args]
        pie = not any(arg in ("--shared", "-r", "--static") for arg in args)
        script = not any(arg in ("--script", "-T") for arg in args)
        return [str(lld), "-m", "elf_x86_64"] + (["-pie"] if pie else []) \
            + (["-T" + str(sdk / "ldscripts/elf_x86_64.x")] if script else []) \
            + ["--eh-frame-hdr", "-z", "max-page-size=0x4000", "-mllvm", "-emulated-tls"] + args + ["--hash-style=gnu"]

    cc = toolchain.prospero_clang
    # The CRT; the C++ runtime is libc++abi's.
    run(cc(["-std=c++20", "-O2", "-fno-exceptions", "-fno-rtti", "-c", native / "app_crt.cpp", "-o", obj / "app_crt.o"]))
    # RADV calls AGC, which the SDK has no stubs for: these name its imports.
    agc = []
    for library, source in (("libSceAgc", "vendor/ps5/sdk/stubs/agc_canary_link_stub.c"),
                            ("libSceAgcDriver", "vendor/ps5/sdk/stubs/agc_driver_canary_link_stub.c")):
        stub_object = obj / (library + "_stub.o")
        run(cc(["-std=c11", "-O2", "-fPIC", "-c", vulkan / source, "-o", stub_object]))
        run(prospero_lld(["--shared", "-soname", library + ".prx", "-o", stubs / (library + ".so"), stub_object]))
        agc.append(stubs / (library + ".so"))

    # ---- PS5_Vulkan tools/radv-link.sh: radv_link_recipe ----
    linker_script = ["-T", vulkan / "tooling/psbc/ps5-pie-unwind.ld", "-L", native]
    link_inputs = ["-L", lib, "--whole-archive", archive, "--no-whole-archive", "--start-group", lib / "libc++.a",
                   lib / "libc++abi.a", lib / "libunwind.a", builtins, platform, "--end-group"]
    flags = ["--wrap=pthread_create", "--wrap=pthread_join", "--wrap=pthread_detach", "--wrap=fclose", "--wrap=fflush"]
    flags += ["--wrap=" + name for name in HEAP]
    flags += ["--defsym=%s=ps5_%s" % (name, name) for name in PLATFORM]
    listing = subprocess.run([str(nm), "--defined-only", str(platform)], capture_output=True, text=True)
    defined = set((listing.stdout if listing.returncode == 0 else "").splitlines())

    def defines(symbol):
        return any(line.endswith(" T " + symbol) for line in defined)

    if defines("ps5_localeconv"):
        flags.append("--defsym=localeconv=ps5_localeconv")
    flags += ["--defsym=%s=ps5_%s" % (name, name) for name in PLATFORM_LIBC]
    flags += ["--defsym=%s=ps5_%s" % (name, name) for name in OPTIONAL if defines("ps5_" + name)]
    # Every bound name stays local: the title converter refuses exports. Written in the
    # build folder, not into PS5_Vulkan's tree as the shell recipe does.
    platform_map = work / "link/radv-platform-local.map"
    with open(platform_map, "w", newline="\n") as stream:
        stream.write("{\n    local:\n")
        for flag in flags:
            if flag.startswith("--defsym="):
                stream.write("        %s;\n" % flag[len("--defsym="):].split("=", 1)[0])
        stream.write("};\n")
    flags += ["--version-script", platform_map]
    # ---- the rest of the link ----
    flags += ["--wrap=mmap", "--wrap=mprotect"]
    local_map = work / "link/local.map"
    with open(local_map, "w", newline="\n") as stream:
        stream.write("{ local: *; };\n")
    extra = os.environ.get("PS5_LINK_EXTRA", "").split()
    shared = code_points(lib.glob("*.so"))
    elf = work / "link/llvm-pie.elf"

    def link(more):
        args = linker_script + ["--eh-frame-hdr"] + flags + more + [
            "--version-script", native / "app-symbols.map", "--version-script", local_map, "--exclude-libs=ALL",
            "--gc-sections", "-e", "_start", "-Map=" + str(work / "link/hookshot.map"), "-o", elf, obj / "app_crt.o",
            *inputs, *agc, *link_inputs, "--as-needed", *shared]
        command = prospero_lld(args)
        # A response file: the command is past what Windows takes on one line.
        response = work / "link/link.rsp"
        with open(response, "w", newline="\n") as stream:
            for arg in command[1:]:
                stream.write('"%s"\n' % arg.replace("\\", "\\\\").replace('"', '\\"'))
        run([command[0], "--rsp-quoting=posix", "@" + str(response)])

    start = time.time()
    link(extra)
    # What the modules a title loads export: the SDK's stubs but libkernel_sys's and
    # libScePosixForWebKit's, and AGC's.
    exported = set()
    for library in shared + agc:
        if library.name in ("libkernel_sys.so", "libScePosixForWebKit.so"):
            continue
        listing = subprocess.run([str(nm), "-D", "--defined-only", str(library)], capture_output=True, text=True)
        exported.update(line.split()[-1] for line in listing.stdout.splitlines() if line.split())
    with open(work / "link/exported.txt", "w", newline="\n") as stream:
        stream.write("".join(symbol + "\n" for symbol in code_points(exported)))

    def undefined(kinds):
        found = set()
        for line in run([nm, "-D", "--undefined-only", elf], capture=True).splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] in kinds:
                found.add(parts[1].split("@")[0])
        return found

    # A weak reference nothing defines reads as null: bound to 0 here, which is what it
    # reads as anyway, so the native tool does not take it for an import.
    weak = work / "link/weak.rsp"
    with open(weak, "w", newline="\n") as stream:
        stream.write("".join("--defsym=%s=0\n" % symbol for symbol in code_points(undefined(("w", "v")) - exported)))
    if weak.stat().st_size:
        link(extra + ["@" + str(weak)])
    print("linked: %d MB (%d s)" % (elf.stat().st_size >> 20, time.time() - start), flush=True)
    null = code_points(undefined(("U",)) - exported)
    if null:
        die("imports that no module a title loads exports (null at run time): " + " ".join(null))
    # The console maps zero-filled data from the title's flexible memory at load; over
    # the limit the launch fails. Refuse such a title here.
    with open(elf, "rb") as stream:
        header = stream.read(64)
        offset, = struct.unpack_from("<Q", header, 32)
        size, count = struct.unpack_from("<HH", header, 54)
        zero = 0
        for index in range(count):
            stream.seek(offset + index * size)
            kind, bits, _, _, _, in_file, in_memory, _ = struct.unpack("<IIQQQQQQ", stream.read(56))
            if kind == 1 and bits & 2:
                zero += in_memory - in_file
    limit = int(os.environ.get("PS5_BSS_LIMIT_MB", "176")) << 20
    print("link.py: zero-filled data (.bss) %.1f MB of %d MB the console's flexible memory allows"
          % (zero / 2**20, limit >> 20), flush=True)
    if zero > limit:
        die(".bss %.1f MB is over PS5_BSS_LIMIT_MB=%d: the console would refuse to load the title"
            % (zero / 2**20, limit >> 20))
    converted = work / "eboot.elf.new"
    run([tool, "link", "--in", elf, "--out", converted, "--stub-dir", lib, "--stub", agc[0], "--stub", agc[1],
         "--module-sdk", "0x02000009", "--companion-sdk", "0x08050001", "--file-name", "eboot.elf"])
    title_id = json.loads(param.read_text())["titleId"]
    app = work / "dist" / title_id
    (app / "sce_sys").mkdir(parents=True, exist_ok=True)
    (app / "sce_module").mkdir(parents=True, exist_ok=True)
    run([tool, "self", "--sign", "--in", converted, "--out", app / "eboot.bin", "--magic", "0x1D3D154F"])
    run([tool, "self", "--inspect", "--file", app / "eboot.bin"], capture=True)
    shutil.copyfile(param, app / "sce_sys/param.json")
    for asset in ("icon0.png", "pic0.dds", "pic1.dds"):
        if (ROOT / "ps5/sce_sys" / asset).is_file():
            shutil.copyfile(ROOT / "ps5/sce_sys" / asset, app / "sce_sys" / asset)
    prx = vulkan / "runtime/libc.prx"
    wanted = (vulkan / "runtime/libc.prx.sha256").read_text().split()[0]
    if hashlib.sha256(prx.read_bytes()).hexdigest() != wanted:
        die("runtime/libc.prx does not match libc.prx.sha256")
    shutil.copyfile(prx, app / "sce_module/libc.prx")
    print("native title: %s (build artifact only; console execution unverified)" % app, flush=True)


if __name__ == "__main__":
    main()
