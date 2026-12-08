#!/usr/bin/env python3
"""Build patched SDL3 from the pinned sdl3-src crate copied by bootstrap."""
import os,pathlib,subprocess
P=pathlib.Path(__file__).resolve().parent
sdk=P/'deps/ps5-payload-sdk'
args=['cmake','-S',str(P/'deps/SDL'),'-B',str(P/'out/sdl'),'-G','Ninja','-DCMAKE_BUILD_TYPE=Release','-DCMAKE_TOOLCHAIN_FILE='+str(P/'sdl/toolchain.cmake'),'-DCMAKE_C_COMPILER=clang-18','-DCMAKE_CXX_COMPILER=clang++-18','-DPS5_PAYLOAD_SDK='+str(sdk),'-DCMAKE_INSTALL_PREFIX='+str(P/'deps/sdl-install')]
args += ['-DHAVE_POSIX_SPAWN=OFF', '-DLIBC_HAS_VFORK=OFF', '-DSDL_STATIC=ON', '-DSDL_SHARED=OFF', '-DSDL_UNIX_CONSOLE_BUILD=ON', '-DSDL_X11=OFF', '-DSDL_WAYLAND=OFF', '-DSDL_KMSDRM=OFF', '-DSDL_OPENGL=OFF', '-DSDL_OPENGLES=OFF', '-DSDL_VULKAN=ON', '-DSDL_OFFSCREEN=ON', '-DSDL_HIDAPI=OFF', '-DSDL_JOYSTICK=ON', '-DSDL_VIRTUAL_JOYSTICK=ON', '-DSDL_AUDIO=ON', '-DSDL_PS5AUDIO=ON', '-DSDL_DUMMYAUDIO=ON', '-DSDL_DISKAUDIO=OFF', '-DSDL_HAPTIC=OFF', '-DSDL_SENSOR=OFF', '-DSDL_OSS=OFF', '-DSDL_ALSA=OFF', '-DSDL_PULSEAUDIO=OFF', '-DSDL_PIPEWIRE=OFF', '-DSDL_JACK=OFF', '-DSDL_SNDIO=OFF', '-DSDL_DBUS=OFF', '-DSDL_IBUS=OFF', '-DSDL_LIBUDEV=OFF', '-DSDL_CAMERA=OFF', '-DSDL_GPU=OFF', '-DSDL_RENDER=OFF', '-DSDL_DIALOG=OFF', '-DSDL_TRAY=OFF', '-DSDL_TEST_LIBRARY=OFF', '-DSDL_TESTS=OFF', '-DSDL_EXAMPLES=OFF', '-DLIBC_HAS_WCSNLEN=OFF', '-DLIBC_HAS_WCSLCPY=OFF', '-DLIBC_HAS_WCSLCAT=OFF']
subprocess.run(args,check=True)
subprocess.run(['cmake','--build',str(P/'out/sdl'),'-j3'],check=True)
subprocess.run(['cmake','--install',str(P/'out/sdl')],check=True)
