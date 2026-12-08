#!/usr/bin/env python3
"""Build native MP BigApp. Does not deploy or claim console verification."""
import pathlib,subprocess,json,argparse
from provenance import inputs,digest,sha
from toolchain import env,normalize_archive
ROOT=pathlib.Path(__file__).resolve().parents[1]; P=ROOT/'ps5'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=pathlib.Path,help='Fresh build directory; Rust objects kept beneath it')
parser.add_argument('--diagnostics',action='store_true',help='Enable bounded run, frame and guest-thread diagnostics')
parser.add_argument("--automation",action="store_true",help="Bounded input/deadline tests with the release renderer")
args=parser.parse_args()
OUT=args.out.resolve() if args.out else P/'out/game-native'
OUT.mkdir(parents=True,exist_ok=True)
env=env.copy();env['CARGO_TARGET_DIR']=str(OUT/'rust-target' if args.out else P/'out/game')
env['RUSTFLAGS']+=' -Ctarget-cpu=znver2 -Crelro-level=partial'
def run(args): subprocess.run(list(map(str,args)),cwd=ROOT,env=env,check=True)
run(['python3',P/'bootstrap.py'])
run(['python3',P/'build-sdl.py'])
lock=json.loads((P/'dependencies.lock.json').read_text())
before=inputs(diagnostics=args.diagnostics,automation=args.automation)
if before['guest_pe_sha256']!=lock['guest_pe_sha256'] or (ROOT/'generated.title').read_text().strip()!='mp tu6':
    raise SystemExit('this native build requires the pinned MP TU6 image')
if before['recompiler']!=lock['recompiler']:
    raise SystemExit('recompiler submodule differs from the pinned build')
run(['cargo','+1.97.1','build','--lib','--no-default-features',*(['--features',','.join(f for f,on in [('diagnostics',args.diagnostics),('automation',args.automation)] if on)] if args.diagnostics or args.automation else []),'--release','--target',P/'x86_64-sie-ps5.json','-Zbuild-std=std,panic_abort','-Zjson-target-spec','-j3'])
objects=[]
for source in sorted((P/'native').glob('*')):
    if source.suffix not in ['.c','.cpp']: continue
    obj=OUT/(source.name+'.o')
    run(['sh',P/'deps/PS5_Vulkan/tooling/prospero-clang18','-O2','-march=znver2','-ffunction-sections','-fdata-sections',
        *(['-std=c++20'] if source.suffix=='.cpp' else ['-std=c11']),
        '-DMW2_PS5_BUILD_ID=\"'+digest(before)[:16]+'\"',
        '-I'+str(P/'deps/sdl-install/include'),'-I'+str(P/'deps/SDL/src/video/khronos'),'-c',source,'-o',obj])
    objects.append(obj)
normalize_archive(pathlib.Path(env['CARGO_TARGET_DIR'])/'x86_64-sie-ps5/release/libmw2_ps5.a',OUT/'rust.a')
run(['bash',P/'tools/link.sh',OUT,*objects,OUT/'rust.a',P/'deps/sdl-install/lib/libSDL3.a'])

# Refuse a mixture of source revisions if files changed while linking.
after=inputs(diagnostics=args.diagnostics,automation=args.automation)
if before!=after:raise SystemExit('build inputs changed during native link; rebuild')
param=json.loads((P/'param.json').read_text())
artifact=OUT/'dist'/param['titleId']/'eboot.bin'
metadata={'inputs':after,'input_digest':digest(after),'self_sha256':sha(artifact),'elf_sha256':sha(OUT/'link/llvm-pie.elf'),'console_verified':False}
(OUT/'build-inputs.json').write_text(json.dumps(metadata,indent=2)+'\n')
