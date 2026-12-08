import os,pathlib
P=pathlib.Path(__file__).resolve().parent
env=os.environ.copy()
env.update(__CARGO_TESTS_ONLY_SRC_ROOT=str(P/'deps/rust-1.97.1/lib/rustlib/src/rust/library'),RUSTC=str(P/'deps/rust-1.97.1/bin/rustc'),PS5_PAYLOAD_SDK=str(P/'deps/ps5-payload-sdk'),PS5_VULKAN=str(P/'deps/PS5_Vulkan'),PS5_CLANG='clang-18',CARGO_TARGET_DIR=str(P/'out/rust'),RUST_LIBC_UNSTABLE_FREEBSD_VERSION='11',RUSTC_BOOTSTRAP='1',RUSTFLAGS='--cfg libc_unstable_freebsd_version="11"')

def normalize_archive(source,dest):
    import subprocess
    names=['stat','fstat','lstat','fstatat','readdir','readdir_r','getdirentries','statfs','fstatfs']
    subprocess.run([str(P/'deps/ps5-payload-sdk/bin/llvm-objcopy'),*['--redefine-sym='+n+'@FBSD_1.0='+n for n in names],str(source),str(dest)],check=True)
