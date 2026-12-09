#!/usr/bin/env python3
"""Build the private PS5 mod (ps5-prompts) from the validated owned MP fastfiles:
PlayStation button prompts, and the menu changes (Play Locally, Game Setup's BOTS
screen, the main menu without its Xbox LIVE entries). Fresh output only."""
import argparse,hashlib,json,pathlib,struct,subprocess,os,sys
from PIL import Image
ROOT=pathlib.Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
# MW2_PS5_PROMPTS_TOOL: the patcher already built (the builder's bundle ships it).
tool=os.environ.get('MW2_PS5_PROMPTS_TOOL')
if tool:tool=pathlib.Path(tool)
else:
 env=os.environ.copy();env['LIBRARY_PATH']=str(ROOT/'ps5/out/host-libs')
 subprocess.run(['cargo','+1.97.1','build','--release','-p','mw2-mapport','--example','ps5_prompts'],cwd=ROOT,env=env,check=True)
 tool=ROOT/'target/release/examples/ps5_prompts'
# MW2_PS5_MENUS_TOOL: the menu editor already built, likewise.
menus=os.environ.get('MW2_PS5_MENUS_TOOL')
if menus:menus=pathlib.Path(menus)
else:
 env=os.environ.copy();env['LIBRARY_PATH']=str(ROOT/'ps5/out/host-libs')
 subprocess.run(['cargo','+1.97.1','build','--release','-p','mw2-mapport','--example','ps5_menus'],cwd=ROOT,env=env,check=True)
 menus=ROOT/'target/release/examples/ps5_menus'
game=ROOT/'mw2/game'
def run(*args):return subprocess.check_output([str(tool),*map(str,args)],cwd=ROOT,text=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
code=game/'code_post_gfx_mp.ff';ui=game/'ui_mp.ff';common=game/'common_mp.ff';patch=ROOT/'mw2/update/patch_mp.ff'
nodes=[line.split('\t') for line in run(code).splitlines()];unodes=[line.split('\t') for line in run(ui).splitlines()]
def node(items,ty,name):
 found=[int(n) for n,t,s in items if t==ty and s==name];assert len(found)==1,(ty,name,found);return found[0]
w,h,_=map(int,run(code,node(nodes,'GfxImage','gamefonts_xenon'),out/'gamefonts.rgba').split());assert (w,h)==(512,1356)
Image.frombytes('RGBA',(w,h),(out/'gamefonts.rgba').read_bytes()).save(out/'gamefonts.png')
records=[]
for n,ty,name in nodes:
 if ty!='Font_s' or name=='fonts/smallDevFont':continue
 path=out/(name.split('/')[-1]+'.bin');run(code,n,path);b=path.read_bytes();assert len(b)%24==0
 for off in range(0,len(b),24):
  v=struct.unpack('>HbbBBBxffff',b[off:off+24])
  if v[0] in [1,2,3,4,5,6,14,15,16,17,18,19,20,21,22,23,188,189]:records.append({'font':name,'code':v[0],'bounds':[int(v[6]*w),int(v[7]*h),int(v[8]*w),int(v[9]*h)]})
(out/'regions.json').write_text(json.dumps(records,indent=2)+'\n')
subprocess.run([sys.executable,str(ROOT/'ps5/assets/make-prompts.py'),str(out/'gamefonts.png'),str(out/'regions.json'),str(out/'art')],check=True)
subprocess.run([sys.executable,str(ROOT/'ps5/assets/make-controller.py'),str(out/'controller')],check=True)
diagrams=[('xenon_controller_top',out/'controller/controller.rgba'),('xenon_controller_lines_classic_mp',out/'controller/callouts.rgba')]
badges=[(f'xenon_controller{i}',out/f'controller/player{i}.rgba') for i in range(1,5)]+[('xenon_controller_button_bg',out/'controller/home.rgba')]
generators=[ROOT/'mapport/examples/ps5_prompts.rs',ROOT/'mapport/examples/ps5_menus.rs',ROOT/'mapport/src/images.rs',*sorted((ROOT/'ps5/assets').glob('*.py')),*sorted((ROOT/'ps5/assets').glob('*.tsv'))]
manifest={ 'generators':{str(p.relative_to(ROOT)):sha(p) for p in generators},'owned_inputs':{p.relative_to(ROOT/'mw2').as_posix():sha(p) for p in [code,ui,common,patch]},'files':{},'native_verified':False,'remaining':['one through four player native screen acceptance']}
for original,rows in [(code,[('gamefonts_xenon',out/'art/gamefonts.rgba')]),(ui,[('ui_button_xenon_3d_a_32x32',out/'art/button-a.rgba')]+diagrams+badges),(common,diagrams)]:
 table=out/(original.stem+'.tsv');table.write_text(''.join(name+'\t'+str(path)+'\n' for name,path in rows))
 target=out/original.name
 image_target=out/'codepost-images.ff' if original==code else out/'ui_mp.prompts.ff' if original==ui else target
 print(run(original,'replace',table,image_target),end='')
 if original==code:print(run(image_target,'labels',ROOT/'ps5/assets/controller-labels.tsv',target),end='')
 if original==ui:print(subprocess.check_output([str(menus),'ui',str(image_target),str(target)],cwd=ROOT,text=True),end='')
 manifest['files'][target.name]={'sha256':sha(target),'bytes':target.stat().st_size}
# The main menu is title update 6's (patch_mp.ff), which a mod's patch_mp.ff replaces.
print(subprocess.check_output([str(menus),'patch',str(patch),str(out/'patch_mp.ff')],cwd=ROOT,text=True),end='')
manifest['files']['patch_mp.ff']={'sha256':sha(out/'patch_mp.ff'),'bytes':(out/'patch_mp.ff').stat().st_size}
(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
