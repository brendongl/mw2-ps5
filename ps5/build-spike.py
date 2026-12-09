#!/usr/bin/env python3
"""Build native Rust/std probe; never reports hardware validation."""
import os, pathlib, subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
P=ROOT/'ps5'; OUT=P/'out/spike'; OUT.mkdir(parents=True,exist_ok=True)
import toolchain
from toolchain import env, normalize_archive
env=env.copy();env["PS5_PARAM"]=str(P/"spike/param.json")
def run(args): subprocess.run(list(map(str,args)),cwd=ROOT,env=env,check=True)
run([*toolchain.CARGO,'build','--manifest-path',P/'spike/Cargo.toml','--release','--target',P/'x86_64-sie-ps5.json','-Zbuild-std=std,panic_abort','-Zjson-target-spec','-j3'])
for name in ['main.c','memory.cpp']:
    run(toolchain.prospero_clang(['-O2','-c',P/'spike'/name,'-o',OUT/(name+'.o')]))
archive=P/'out/rust/x86_64-sie-ps5/release/libmw2_ps5_spike.a'
normalize_archive(archive,OUT/'rust.a')
run([toolchain.PYTHON,P/'tools/link.py',OUT,OUT/'main.c.o',OUT/'memory.cpp.o',OUT/'rust.a'])
