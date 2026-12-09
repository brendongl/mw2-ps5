"""Where the build's tools are, for both layouts it runs from.

A development tree keeps private copies under ps5/deps (ps5/bootstrap.py) and uses the
system's clang-18 and rustup's 1.97.1. The builder's bundle names one folder in
MW2_PS5_TOOLS that holds everything already built for the host: no compiler, shell,
git or network is asked of the machine.
"""
import os,pathlib,shutil,subprocess,sys
P=pathlib.Path(__file__).resolve().parent
ROOT=P.parent
EXE='.exe' if os.name=='nt' else ''
TOOLS=pathlib.Path(os.environ['MW2_PS5_TOOLS']).resolve() if os.environ.get('MW2_PS5_TOOLS') else None
BUNDLED=TOOLS is not None
D=TOOLS if BUNDLED else P/'deps'
SDK=D/'ps5-payload-sdk'
VULKAN=D/'PS5_Vulkan'
RUST=D/('rust' if BUNDLED else 'rust-1.97.1')
SDL=D/'sdl-install'
KHRONOS=SDL/'khronos' if BUNDLED else D/'SDL/src/video/khronos'
PYTHON=sys.executable
if BUNDLED:
    LLVM_BIN=TOOLS/'llvm/bin'
    CLANG=[str(LLVM_BIN/('clang'+EXE))]
    CARGO=[str(RUST/('bin/cargo'+EXE))]
    NATIVE_TOOL=TOOLS/('bin/ps5-native-tool'+EXE)
else:
    _clang=shutil.which(os.environ.get('PS5_CLANG') or 'clang-18') or 'clang-18'
    # /usr/bin/clang-18 is a link into the LLVM folder that holds ld.lld and the rest.
    # PS5_LLVM_BIN: another LLVM's linker and binary tools (the pinned release was
    # linked by the payload SDK's wrapper, which took the newest lld installed).
    LLVM_BIN=pathlib.Path(os.environ.get('PS5_LLVM_BIN') or pathlib.Path(_clang).resolve().parent)
    CLANG=[_clang]
    CARGO=['cargo','+1.97.1']
    NATIVE_TOOL=VULKAN/'build/host/ps5-native-tool'

def llvm(name):
    return LLVM_BIN/(name+EXE)

def prospero_clang(args):
    """PS5_Vulkan's tooling/prospero-clang18: the compiler target and the SDK's paths."""
    return [*CLANG,'-target','x86_64-sie-ps5','-fvisibility-nodllstorageclass=default','-isysroot',str(SDK),
            '-isystem',str(SDK/'target/include/c++/v1'),'-isystem',str(SDK/'target/include'),
            '-fno-stack-protector','-fno-plt','-femulated-tls','-fdenormal-fp-math=ieee',*map(str,args)]

env=os.environ.copy()
env.update(__CARGO_TESTS_ONLY_SRC_ROOT=str(RUST/'lib/rustlib/src/rust/library'),RUSTC=str(RUST/('bin/rustc'+EXE)),PS5_PAYLOAD_SDK=str(SDK),PS5_VULKAN=str(VULKAN),PS5_CLANG=CLANG[0],CARGO_TARGET_DIR=str(P/'out/rust'),RUST_LIBC_UNSTABLE_FREEBSD_VERSION='11',RUSTC_BOOTSTRAP='1',RUSTFLAGS='--cfg libc_unstable_freebsd_version="11"')
if BUNDLED:
    # The crates the build takes from crates.io are in the bundle; nothing is fetched.
    # ([source] cannot be set from the environment: a config file in a cargo home of
    # the bundle's own, which also keeps the machine's ~/.cargo out of the build.)
    _home=pathlib.Path(os.environ.get('CARGO_HOME_MW2') or ROOT/'work/cargo-home')
    _home.mkdir(parents=True,exist_ok=True)
    (_home/'config.toml').write_text('[source.crates-io]\nreplace-with = "vendored-sources"\n\n[source.vendored-sources]\ndirectory = \''+(TOOLS/'vendor').as_posix()+'\'\n\n[net]\noffline = true\n')
    env.update(CARGO_HOME=str(_home),PATH=str(RUST/'bin')+os.pathsep+env.get('PATH',''))
    for name in ('RUSTUP_TOOLCHAIN','RUSTUP_HOME','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','CARGO_BUILD_TARGET'):
        env.pop(name,None)
    if os.name!='nt':
        # Build scripts are linked for the host. .cargo/config.toml names clang-18, the
        # development machine's; here it is whatever C compiler the system has.
        env['CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER']=os.environ.get('MW2_HOST_CC') or 'cc'

def normalize_archive(source,dest):
    names=['stat','fstat','lstat','fstatat','readdir','readdir_r','getdirentries','statfs','fstatfs']
    subprocess.run([str(llvm('llvm-objcopy')),*['--redefine-sym='+n+'@FBSD_1.0='+n for n in names],str(source),str(dest)],check=True)
