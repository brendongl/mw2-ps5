#!/usr/bin/env python3
"""Build headless Linux regressions; --strict-memory uses the native allocation plan."""
import argparse,os,pathlib,subprocess
P=pathlib.Path(__file__).resolve().parent;ROOT=P.parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--strict-memory',action='store_true')
args=parser.parse_args()
registry=pathlib.Path(os.environ.get('CARGO_HOME',str(pathlib.Path.home()/'.cargo')))
found=list(registry.glob('registry/src/*/sdl3-src-3.4.18/SDL'))
if len(found)!=1:raise SystemExit('cargo fetch first: need pinned SDL3 crate')
sdl=found[0]
def run(command,env=None):subprocess.run(list(map(str,command)),cwd=ROOT,env=env,check=True)
headless=['-DSDL_X11=OFF','-DSDL_WAYLAND=OFF','-DSDL_KMSDRM=OFF','-DSDL_UNIX_CONSOLE_BUILD=ON']
# Standalone host SDL is for the ASan/UBSan four-controller bridge test.
run(['cmake','-S',sdl,'-B',P/'out/sdl-host','-G','Ninja','-DCMAKE_BUILD_TYPE=Release',
     '-DSDL_STATIC=ON','-DSDL_SHARED=OFF','-DSDL_TEST_LIBRARY=OFF',*headless,
     *['-DSDL_'+name+'=OFF' for name in ['ALSA','JACK','PIPEWIRE','PULSEAUDIO','SNDIO','OSS','DBUS','IBUS','LIBUDEV']]])
run(['cmake','--build',P/'out/sdl-host','-j3'])
# A run host needs only the Vulkan loader runtime; no system development package.
libs=P/'out/host-libs';libs.mkdir(exist_ok=True)
loader=pathlib.Path('/usr/lib/x86_64-linux-gnu/libvulkan.so.1')
if not loader.is_file():raise SystemExit('host Vulkan loader unavailable')
link=libs/'libvulkan.so'
if not link.exists():link.symlink_to(loader)
target=P/'out/host-game'
# CMake can retain the first toolchain path in CMakeSystem.cmake. Update options
# explicitly if an interrupted build configured desktop SDL before this helper.
for cache in target.glob('release/build/sdl3-sys-*/out/build/CMakeCache.txt'):
 run(['cmake','-S',sdl,'-B',cache.parent,*headless])
env=os.environ.copy();env.update(CMAKE_TOOLCHAIN_FILE_x86_64_unknown_linux_gnu=str(P/'tests/host-sdl.cmake'),
 LIBRARY_PATH=str(libs)+(':'+env['LIBRARY_PATH'] if env.get('LIBRARY_PATH') else ''),CARGO_TARGET_DIR=str(target))
run(['cargo','+1.97.1','build','--bin','mw2','--release','-j3',*(['--features','ps5-host-memory'] if args.strict_memory else [])],env)
