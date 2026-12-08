#!/usr/bin/env python3
"""Compare target-compiled C SDK and Rust libc layouts; neither is executed."""
import pathlib,subprocess,json
from toolchain import env
P=pathlib.Path(__file__).resolve().parent
OUT=P/'out/abi';OUT.mkdir(parents=True,exist_ok=True)
fields={
 'stat_size':('sizeof(struct stat)','size_of::<libc::stat>()'),
 'stat_file_size':('offsetof(struct stat,st_size)','offset_of!(libc::stat,st_size)'),
 'stat_mtime':('offsetof(struct stat,st_mtim)','offset_of!(libc::stat,st_mtime)'),
 'stat_mode':('offsetof(struct stat,st_mode)','offset_of!(libc::stat,st_mode)'),
 'dirent_size':('sizeof(struct dirent)','size_of::<libc::dirent>()'),
 'dirent_name':('offsetof(struct dirent,d_name)','offset_of!(libc::dirent,d_name)'),
 'dirent_ino':('offsetof(struct dirent,d_fileno)','offset_of!(libc::dirent,d_fileno)'),
 'dirent_type':('offsetof(struct dirent,d_type)','offset_of!(libc::dirent,d_type)'),
 'dirent_namlen':('offsetof(struct dirent,d_namlen)','offset_of!(libc::dirent,d_namlen)'),
 'pthread_attr':('sizeof(pthread_attr_t)','size_of::<libc::pthread_attr_t>()'),
 'pthread_mutex':('sizeof(pthread_mutex_t)','size_of::<libc::pthread_mutex_t>()'),
 'pthread_cond':('sizeof(pthread_cond_t)','size_of::<libc::pthread_cond_t>()'),
 'timespec':('sizeof(struct timespec)','size_of::<libc::timespec>()'),
 'sockaddr_in':('sizeof(struct sockaddr_in)','size_of::<libc::sockaddr_in>()'),
 'sockaddr_family':('offsetof(struct sockaddr_in,sin_family)','offset_of!(libc::sockaddr_in,sin_family)'),
 'sockaddr_port':('offsetof(struct sockaddr_in,sin_port)','offset_of!(libc::sockaddr_in,sin_port)'),
 'sigaction':('sizeof(struct sigaction)','size_of::<libc::sigaction>()'),
 'open_create':('O_CREAT','libc::O_CREAT as usize'),
 'open_truncate':('O_TRUNC','libc::O_TRUNC as usize'),
 'clock_monotonic':('CLOCK_MONOTONIC','libc::CLOCK_MONOTONIC as usize'),
}
c='#include <stddef.h>\n#include <sys/stat.h>\n#include <dirent.h>\n#include <pthread.h>\n#include <netinet/in.h>\n#include <signal.h>\n#include <fcntl.h>\n#include <time.h>\n'
r='use std::mem::{size_of,offset_of};\n'
for key,(ce,re) in fields.items():
 c+=f'char ABI_{key}[({ce})+1];\n'
 r+=f'#[unsafe(no_mangle)] pub static ABI_{key}:[u8;({re})+1]=[0;({re})+1];\n'
(OUT/'abi.c').write_text(c);(P/'abi/src/lib.rs').write_text(r)
def run(args):subprocess.run(list(map(str,args)),env=env,check=True,cwd=P.parent)
run(['sh',P/'deps/PS5_Vulkan/tooling/prospero-clang18','-c',OUT/'abi.c','-o',OUT/'c.o'])
run(['cargo','+1.97.1','build','--manifest-path',P/'abi/Cargo.toml','--release','--target',P/'x86_64-sie-ps5.json','-Zbuild-std=std,panic_abort','-Zjson-target-spec','-j3'])
def symbols(path):
 s=subprocess.check_output([str(P/'deps/ps5-payload-sdk/bin/llvm-nm'),'--print-size','--defined-only',str(path)],text=True)
 out={}
 for line in s.splitlines():
  parts=line.split()
  if len(parts)==4 and parts[3].startswith('ABI_'):out[parts[3][4:]]=int(parts[1],16)-1
 return out
c=symbols(OUT/'c.o');r=symbols(P/'out/rust/x86_64-sie-ps5/release/libmw2_ps5_abi.a')
result={k:{'sdk_c':c.get(k),'rust':r.get(k),'match':k in c and c.get(k)==r.get(k)} for k in fields}
(OUT/'result.json').write_text(json.dumps(result,indent=2)+'\n')
for k,v in result.items():print(k,v)
assert all(v['match'] for v in result.values()),'C/Rust ABI mismatch'
print(f'PASS: {len(result)} target ABI comparisons (not console execution)')
