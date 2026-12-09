#!/usr/bin/env python3
"""Inspect the linked host ELF and signed SELF; never substitutes for gameplay."""
import pathlib,re,subprocess,json,struct,hashlib,argparse,toolchain
P=pathlib.Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--build-dir',type=pathlib.Path,default=P/'out/game-native')
args=parser.parse_args()
OUT=args.build_dir.resolve(); elf=OUT/'link/llvm-pie.elf'
nm=str(toolchain.llvm('llvm-nm'))
def symbols(path):
 out={}
 for line in subprocess.check_output([nm,'--defined-only',str(path)],text=True).splitlines():
  v=line.split()
  if len(v)==3 and (v[2] not in out or v[1]=='T'):out[v[2]]=(v[0],v[1])
 return out
archive=symbols(OUT/'rust.a'); final=symbols(elf)
hooks=sorted(n for n,(_,kind) in archive.items() if kind=='T' and re.fullmatch(r'sub_[0-9A-F]{8}',n))
build=json.loads((OUT/'build-inputs.json').read_text())
diagnostic=build['inputs'].get('native_diagnostics',False)
# MP TU6 diagnostic hooks: replay recorder, predicate waits and four engine log
# functions (src/title.toml and src/hooks/engine_log.rs).
extra={'sub_820E4848','sub_823F0C80','sub_8227F448','sub_8227F540','sub_8227F5E0','sub_8227F708'}
# 65: SV_SpawnServer (hooks/split_screen_clients.rs) joined the 64. 66: Cbuf_AddText,
# diagnostic only before, is in every build for the Display screen
# (hooks/display_command.rs).
assert len(hooks)==(72 if diagnostic else 66),(len(hooks),'unexpected MP TU6 hook count')
assert (extra.issubset(hooks) if diagnostic else not extra.intersection(hooks))
linkmap=(OUT/'link/hookshot.map').read_text().splitlines()
for name in hooks:
 assert name in final,'lost hook '+name
 # All 65 strong overrides must come from the runtime, not a guest chunk.
 address=int(final[name][0],16)
 entries=[l for l in linkmap if 'rust.a(mw2_ps5-' in l and ':(.text.' in l
          and int(l.split()[0],16)<=address<int(l.split()[0],16)+int(l.split()[2],16)]
 assert len(entries)==1,(name,entries) # LLVM can merge identical hook bodies.
for n in ['mw2_game_main','mw2_ps5_pads_init','mw2_ps5_map_physical','mw2_ps5_install_faults','vkGetInstanceProcAddr','ppc_setjmp_call','ppc_longjmp']:
 assert n in final,'missing native bridge '+n
expected=json.loads((P/'dependencies.lock.json').read_text())['guest_pe_sha256']
assert expected.encode() in elf.read_bytes(),'native image compatibility hash missing'
header=elf.read_bytes()[:64]; phoff=struct.unpack_from('<Q',header,32)[0]; entsize,count=struct.unpack_from('<HH',header,54)
zero=0
with elf.open('rb') as f:
 for i in range(count):
  f.seek(phoff+i*entsize);kind,flags,_,_,_,filebytes,membytes,_=struct.unpack('<IIQQQQQQ',f.read(56))
  if kind==1 and flags&2:zero+=membytes-filebytes
assert zero<176*1024**2
param=json.loads((P/'param.json').read_text());title=param['titleId'];pkg=OUT/'dist'/title
self=pkg/'eboot.bin'
inspect=subprocess.check_output([str(toolchain.NATIVE_TOOL),'self','--inspect','--file',str(self)],text=True)
(OUT/'self-inspect.txt').write_text(inspect)
imports=subprocess.check_output([nm,'-D','--undefined-only',str(elf)],text=True)
banned=['__errno_location','gettid','setsid','vfork','fork','setns']
for name in banned:assert not re.search(r'\b'+name+r'(?:@|\s|$)',imports),'desktop import '+name
result={'title_id':title,'guest_pe_sha256':expected,'upstream_mp_tu6_hooks':len(hooks),'all_hooks_from_runtime':True,'zero_filled_bytes':zero,'self_bytes':self.stat().st_size,'self_sha256':hashlib.sha256(self.read_bytes()).hexdigest(),'libc_sha256':hashlib.sha256((pkg/'sce_module/libc.prx').read_bytes()).hexdigest(),'console_execution':'NOT TESTED','gameplay_fps':'NOT MEASURED'}
(OUT/'artifact-check.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
