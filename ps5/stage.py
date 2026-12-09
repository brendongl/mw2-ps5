#!/usr/bin/env python3
"""Stage a private, content-complete development app; no deployment or publication."""
import argparse,json,os,pathlib,shutil,subprocess,sys,tempfile
from provenance import P,ROOT,inputs,digest,sha
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--build-dir',type=pathlib.Path,default=P/'out/game-native')
parser.add_argument('--prompts-dir',type=pathlib.Path,help='Private build-prompts.py output; required for MVP staging')
parser.add_argument('--bots-dir',type=pathlib.Path,help='A Bot Warfare mod folder (mods/bot_warfare of its release), staged as mods/bot_warfare')
parser.add_argument('--dest',type=pathlib.Path,help='Stage into exactly this new directory instead of ps5/dist/<title>-<build>')
parser.add_argument('--link',action='store_true',help='Hard-link the game data instead of copying it (same disk only; falls back to a copy)')
parser.add_argument('--verify',type=pathlib.Path,help='Verify an already staged directory against its manifest')
args=parser.parse_args()
def check(stage):
 manifest=json.loads((stage/'manifest.json').read_text())
 for name,item in manifest['files'].items():
  file=stage/name
  if file.is_symlink() or not file.is_file() or file.stat().st_size!=item['bytes'] or sha(file)!=item['sha256']:
   raise SystemExit('staged file mismatch: '+name)
 actual={f.relative_to(stage).as_posix() for f in stage.rglob('*') if f.is_file() and f!=stage/'manifest.json'}
 if actual!=set(manifest['files']):raise SystemExit('unexpected or missing staged files')
 print('Verified',len(actual),'files; console execution and performance remain untested.')
if args.verify:
 check(args.verify.resolve());raise SystemExit(0)
if args.prompts_dir is None:raise SystemExit('--prompts-dir is required: build the private PlayStation prompt mod first')
prompts=args.prompts_dir.resolve();pm=json.loads((prompts/'manifest.json').read_text())
generators=[ROOT/'mapport/examples/ps5_prompts.rs',ROOT/'mapport/examples/ps5_menus.rs',ROOT/'mapport/src/images.rs',*sorted((ROOT/'ps5/assets').glob('*.py')),*sorted((ROOT/'ps5/assets').glob('*.tsv'))]
if pm.get('generators')!={str(p.relative_to(ROOT)):sha(p) for p in generators}:raise SystemExit('prompt generators changed; rebuild private artwork before staging')
required={'code_post_gfx_mp.ff','ui_mp.ff','common_mp.ff','patch_mp.ff'}
owned={'game/code_post_gfx_mp.ff','game/ui_mp.ff','game/common_mp.ff','update/patch_mp.ff'}
if set(pm['files'])!=required or set(pm['owned_inputs'])!=owned:raise SystemExit('incomplete PlayStation prompt manifest; rebuild it')
for name in required:
 file=prompts/name;item=pm['files'][name]
 if file.is_symlink() or not file.is_file() or file.stat().st_size!=item['bytes'] or sha(file)!=item['sha256']:raise SystemExit('prompt asset mismatch: '+name)
for name in owned:
 if sha(ROOT/'mw2'/name)!=pm['owned_inputs'][name]:raise SystemExit('prompt mod built from different owned input: '+name)
bots=args.bots_dir.resolve() if args.bots_dir else None
if bots and not (bots/'maps/mp/bots/_bot.gsc').is_file():raise SystemExit('not a Bot Warfare mod folder: '+str(bots))
build_dir=args.build_dir.resolve()
subprocess.run([sys.executable,P/'check-artifact.py','--build-dir',build_dir],check=True)
build=json.loads((build_dir/'build-inputs.json').read_text())
if build['inputs']!=inputs(diagnostics=build['inputs'].get('native_diagnostics',False),automation=build['inputs'].get('native_automation',False)):raise SystemExit('source/image changed after build; rebuild before staging')
param=json.loads((P/'param.json').read_text());title=param['titleId']
source=build_dir/'dist'/title
if sha(source/'eboot.bin')!=build['self_sha256']:raise SystemExit('SELF changed after build')
dest=args.dest.resolve() if args.dest else P/'dist'/(title+'-'+build['self_sha256'][:12])
parent=dest.parent;parent.mkdir(parents=True,exist_ok=True)
def place(source,target):
 # One file. A hard link costs no disk and no time; a copy is the fallback.
 if args.link:
  try:os.link(source,target);return
  except OSError:pass
 shutil.copyfile(source,target)
def place_tree(source,target):
 for file in sorted(source.rglob('*')):
  if file.is_dir():continue
  out=target/file.relative_to(source);out.parent.mkdir(parents=True,exist_ok=True);place(file,out)
if dest.exists():check(dest);print(dest);raise SystemExit(0)
with tempfile.TemporaryDirectory(prefix='stage-',dir=parent) as temp:
 staging=pathlib.Path(temp)/title
 shutil.copytree(source,staging)
 place(ROOT/'mw2/default_mp.xex',staging/'default_mp.xex')
 place_tree(ROOT/'mw2/game',staging/'game')
 mod=staging/'mods/ps5-prompts';mod.mkdir(parents=True)
 for name in sorted(required):shutil.copyfile(prompts/name,mod/name)
 if bots:place_tree(bots,staging/'mods/bot_warfare')
 (staging/'DEVELOPMENT.txt').write_text('MW2 native PS5 development build. No PS5 execution or performance claim.\nSaves/logs: /data/mw2-ps5. Keep this directory intact when replacing the app.\nOwned game content: private use; do not publish this package.\n')
 manifest={'title_id':title,'input_digest':build['input_digest'],'self_sha256':build['self_sha256'],
           'console_verified':False,'files':{}}
 for file in sorted(staging.rglob('*')):
  if file.is_symlink():raise SystemExit('unexpected symlink in staged app: '+str(file))
  if file.is_file():manifest['files'][file.relative_to(staging).as_posix()]={'bytes':file.stat().st_size,'sha256':sha(file)}
 (staging/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 check(staging)
 staging.rename(dest)
print(dest)
