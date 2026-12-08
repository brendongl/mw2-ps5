#!/usr/bin/env python3
"""Real SDL + mocked console input; real VM watch; failure-injected native arena."""
import os,pathlib,subprocess,tempfile,json
P=pathlib.Path(__file__).resolve().parent
ROOT=P.parent
OUT=P/'out'
SDL=OUT/'sdl-host/libSDL3.a'
if not SDL.exists():
    raise SystemExit('Build the headless host SDL first (see ps5/DEVELOPMENT.md).')
results=[]
def run(args):
    result=subprocess.run(list(map(str,args)),cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    print(result.stdout,end='')
    if result.returncode: raise SystemExit(result.returncode)
    return result.stdout
with tempfile.TemporaryDirectory(prefix='mw2-ps5-host-') as tmp:
    T=pathlib.Path(tmp)
    include=T/'include/ps5platform';include.mkdir(parents=True)
    sdk=P/'deps/ps5-payload-sdk/target/include/ps5platform'
    (include/'shm.h').write_text((sdk/'shm.h').read_text())
    declarations=[s for s in (sdk/'kernel.h').read_text().splitlines() if s.startswith('int32_t sceKernelMprotect(') or s.startswith('int32_t sceKernelQueryMemoryProtection(')]
    assert len(declarations)==2
    (include/'kernel.h').write_text('#include <stdint.h>\n#include <stddef.h>\n'+'\n'.join(declarations))
    run(['rustc','+1.97.1','--edition=2024','--test',ROOT/'src/runtime/gpu/vulkan/constant_mask.rs','-o',T/'constant-mask-test'])
    results.append({'test':'constant-window-mask','output':run([T/'constant-mask-test']).strip(),'passed':True})
    run(['rustc','+1.97.1','--edition=2024','--test',ROOT/'src/runtime/gpu/vulkan/index_cache.rs','-o',T/'index-cache-test'])
    results.append({'test':'index-cache-coherency','output':run([T/'index-cache-test']).strip(),'passed':True})
    run(['rustc','+1.97.1','--edition=2024','--test',ROOT/'src/runtime/frame_times.rs','-o',T/'frame-times-test'])
    results.append({'test':'frame-time-quantiles','output':run([T/'frame-times-test']).strip(),'passed':True})
    run(['rustc','+1.97.1','--edition=2024',P/'tests/fs.rs','-o',T/'fs-test'])
    results.append({'test':'native-filesystem','output':run([T/'fs-test',T]).strip(),'passed':True})
    flags=['-O2','-g','-UNDEBUG','-fsanitize=address,undefined']
    run(['clang-18',*flags,P/'tests/display_mode_test.c','-o',T/'display-test'])
    results.append({'test':'display-mode','output':run([T/'display-test']).strip(),'passed':True})
    run(['clang-18',*flags,'-I'+str(T/'include'),'-Dsysconf=test_sysconf','-c',P/'native/memory.c','-o',T/'memory.o'])
    run(['clang-18',*flags,'-I'+str(T/'include'),P/'tests/memory_test.c',P/'native/protect.c',T/'memory.o','-o',T/'memory-test'])
    results.append({'test':'native-memory','output':run([T/'memory-test']).strip(),'passed':True})
    run(['clang++-18','-std=c++20',*flags,'-I'+str(P/'deps/sdl-install/include'),P/'tests/pad_test.cpp',P/'native/pad.cpp',SDL,'-ldl','-lm','-pthread','-o',T/'pad-test'])
    results.append({'test':'four-pad','output':run([T/'pad-test']).strip(),'passed':True})
    run(['clang-18','-O2','-c',P/'tests/watch_host.c','-o',T/'watch.o'])
    run(['rustc','+1.97.1','--edition=2024','-O','-Cpanic=abort','-Aexplicit_builtin_cfgs_in_flags','--cfg','target_vendor="sie"',P/'tests/watch.rs','-Clink-arg='+str(T/'watch.o'),'-o',T/'watch-test'])
    results.append({'test':'16k-write-watch','output':run([T/'watch-test']).strip(),'passed':True})
(OUT/'host-tests.json').write_text(json.dumps({'console_verified':False,'tests':results},indent=2)+'\n')
