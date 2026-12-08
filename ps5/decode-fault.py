#!/usr/bin/env python3
"""Decode a native crash offline, verifying the build and accounting for ASLR."""
import argparse,json,pathlib,re,struct,subprocess,shutil
from provenance import P,sha

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--build-dir',type=pathlib.Path,required=True)
parser.add_argument('--log',type=pathlib.Path,required=True)
args=parser.parse_args()
build=args.build_dir.resolve()
metadata=json.loads((build/'build-inputs.json').read_text())
title=json.loads((P/'param.json').read_text())['titleId']
if sha(build/'dist'/title/'eboot.bin')!=metadata['self_sha256']:
    raise SystemExit('SELF does not match the build record')
lines=[line for line in args.log.read_text(errors='replace').splitlines() if 'MW2 PS5 fatal signal=' in line]
if not lines:raise SystemExit('no native fatal signal record in log')
fields=dict(re.findall(r'(\w+)=(\S+)',lines[-1]))
if fields.get('build')!=metadata['input_digest'][:16]:
    raise SystemExit('crash belongs to a different or unidentified build')
if not all(key in fields for key in ('rip','anchor')):
    raise SystemExit('crash lacks RIP/anchor; cannot remove load-address bias')
elf=build/'link/llvm-pie.elf'
if sha(elf)!=metadata.get('elf_sha256'):
    raise SystemExit('ELF does not match the build record')
nm=P/'deps/ps5-payload-sdk/bin/llvm-nm'
symbols=subprocess.check_output([nm,'--defined-only',elf],text=True)
anchors=[int(line.split()[0],16) for line in symbols.splitlines()
         if len(line.split())==3 and line.split()[2]=='mw2_game_main']
if len(anchors)!=1:raise SystemExit('ELF lacks a unique game entry anchor')
bias=int(fields['anchor'],16)-anchors[0]
address=int(fields['rip'],16)-bias
data=elf.read_bytes();offset=struct.unpack_from('<Q',data,32)[0]
size,count=struct.unpack_from('<HH',data,54)
executable=False
for i in range(count):
    kind,flags,_,vaddr,_,_,length,_=struct.unpack_from('<IIQQQQQQ',data,offset+i*size)
    executable |= kind==1 and bool(flags&1) and vaddr<=address<vaddr+length
if not executable:
    raise SystemExit('RIP is outside this application code; a system-module map is needed')
print('Verified build',fields['build'],'load bias',hex(bias),'ELF PC',hex(address))
decoder=shutil.which('llvm-addr2line-18')
if not decoder:raise SystemExit('install LLVM18 host tools: llvm-addr2line-18 is required')
subprocess.run([decoder,'-e',elf,'-f','-C','-i',hex(address)],check=True)
