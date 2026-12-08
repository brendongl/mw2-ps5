#!/usr/bin/env python3
"""Copy pinned dependencies privately; never modify the source SDK/toolchain."""
import argparse,hashlib,json,os,pathlib,shutil,subprocess,tempfile
P=pathlib.Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--dest',type=pathlib.Path,default=P/'deps',help='Fresh private destination for bootstrap verification')
parser.add_argument('--sdk-source',type=pathlib.Path)
parser.add_argument('--vulkan-source',type=pathlib.Path)
parser.add_argument('--radv-archive',type=pathlib.Path,help='Longshot file-quota patched archive')
parser.add_argument('--sdl-source',type=pathlib.Path,help='SDL directory from sdl3-src 3.4.18')
args=parser.parse_args()
D=args.dest.resolve();D.mkdir(parents=True,exist_ok=True)
lock=json.loads((P/'dependencies.lock.json').read_text())
def sha(path):
 with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def verify_tree(path,files):
 for name,digest in files.items():
  file=path/name
  if not file.is_file() or sha(file)!=digest:raise SystemExit('dependency hash mismatch: '+str(file))
def copy_tree(name,source,files):
 dest=D/name
 if dest.exists():verify_tree(dest,files);return
 if source is None:raise SystemExit('missing '+name+': pass its source directory; see README')
 if source.resolve()==dest.resolve():raise SystemExit('source must be separate from private copy')
 with tempfile.TemporaryDirectory(prefix=name+'-',dir=D) as temp:
  staging=pathlib.Path(temp)/'tree';shutil.copytree(source,staging,symlinks=True)
  if name=='PS5_Vulkan':
   if args.radv_archive is None:raise SystemExit('--radv-archive required for first copy')
   shutil.copyfile(args.radv_archive,staging/'.deps/native/radv-release/lib/libvulkan_radeon.ps5.a')
  verify_tree(staging,files);staging.rename(dest)
copy_tree('ps5-payload-sdk',args.sdk_source,lock['sdk_files'])
copy_tree('PS5_Vulkan',args.vulkan_source,lock['vulkan_files'])
compiler=pathlib.Path(subprocess.check_output(['rustup','which','--toolchain','1.97.1','rustc'],text=True).strip())
rust=D/'rust-1.97.1'
if not rust.exists():
 with tempfile.TemporaryDirectory(prefix='rust-',dir=D) as temp:
  staging=pathlib.Path(temp)/'tree';shutil.copytree(compiler.parent.parent,staging,symlinks=True)
  source=staging/'lib/rustlib/src/rust/library/std/src/sys/fs/unix.rs'
  original='d_ino: (*entry_ptr).d_fileno,';patched='d_ino: (*entry_ptr).d_fileno as u64,'
  text=source.read_text()
  if text.count(original)!=1:raise SystemExit('unexpected Rust std source; refusing patch')
  source.write_text(text.replace(original,patched));staging.rename(rust)
verify_tree(rust,lock['rust_files'])
sdl=D/'SDL'
if not sdl.exists():
 source=args.sdl_source
 if source is None:
  found=list(pathlib.Path(os.environ.get('CARGO_HOME',str(pathlib.Path.home()/'.cargo'))).glob('registry/src/*/sdl3-src-3.4.18/SDL'))
  if len(found)!=1:raise SystemExit('cargo fetch or pass --sdl-source for SDL 3.4.18')
  source=found[0]
 verify_tree(source,lock['sdl_pristine_files'])
 with tempfile.TemporaryDirectory(prefix='sdl-',dir=D) as temp:
  staging=pathlib.Path(temp)/'tree';shutil.copytree(source,staging)
  subprocess.run(['python3',P/'tools/prepare-sdl.py',staging],check=True)
  staging.rename(sdl)
else:
 subprocess.run(['python3',P/'tools/prepare-sdl.py',sdl],check=True)
print('Pinned private dependencies verified. Source directories left untouched.')
